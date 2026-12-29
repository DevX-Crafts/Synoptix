"""Tesseract OCR adapter (local, subprocess based, lazy availability probing).

Tesseract 5.x is the proven local OCR engine used by default. It provides
word-level bounding boxes and per-word confidence values which are propagated
unchanged into the evidence records (normalized to 0..1). No confidence value
is fabricated when Tesseract does not report one.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
from typing import Optional

import numpy as np

from synoptix_engine.core.errors import ExtractionError, InvalidConfigurationError, OCRUnavailableError
from synoptix_engine.ocr.base import OcrAvailability, OcrOrientation, OcrPageResult, OcrWord

_AVAILABILITY_CACHE: dict[str, OcrAvailability] = {}
_CACHE_LOCK = threading.Lock()
_VERSION_RE = re.compile(r"tesseract\s+v?([0-9][0-9A-Za-z.\-]*)")


def _subprocess_flags() -> int:
    if os.name == "nt":
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0


class TesseractOcrEngine:
    """Lazy-loading Tesseract wrapper.

    The engine is initialized cheaply: the first ``availability()`` call probes
    the executable once and caches version and installed language data.
    Tesseract itself is executed on demand; nothing is loaded at import time.
    """

    def __init__(self, executable: Optional[str] = None, *, default_languages: Optional[list[str]] = None) -> None:
        self.executable = executable or shutil.which("tesseract") or self._common_path()
        self.default_languages = list(default_languages or ["eng"])
        self._availability: Optional[OcrAvailability] = None
        self._lock = threading.Lock()
        self._pytesseract = None

    @staticmethod
    def _common_path() -> Optional[str]:
        candidates = [
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
            "/usr/bin/tesseract",
            "/usr/local/bin/tesseract",
            "/opt/homebrew/bin/tesseract",
        ]
        for candidate in candidates:
            if os.path.exists(candidate):
                return candidate
        return None

    # -- probing ------------------------------------------------------------
    def availability(self) -> OcrAvailability:
        with self._lock:
            if self._availability is not None:
                return self._availability
            key = self.executable or "<missing>"
            with _CACHE_LOCK:
                cached = _AVAILABILITY_CACHE.get(key)
            if cached is not None:
                self._availability = cached
                return cached
            result = self._probe()
            with _CACHE_LOCK:
                _AVAILABILITY_CACHE[key] = result
            self._availability = result
            return result

    def _probe(self) -> OcrAvailability:
        if not self.executable or not os.path.exists(self.executable) and not shutil.which(self.executable):
            return OcrAvailability(
                available=False,
                error="Tesseract executable was not found. Install Tesseract OCR or set SYNOPTIX_TESSERACT_CMD.",
                executable=self.executable,
            )
        try:
            version_proc = subprocess.run(
                [self.executable, "--version"],
                capture_output=True,
                text=True,
                timeout=15,
                creationflags=_subprocess_flags(),
            )
            version_output = (version_proc.stdout or "") + "\n" + (version_proc.stderr or "")
            match = _VERSION_RE.search(version_output)
            version = match.group(1) if match else None
            langs_proc = subprocess.run(
                [self.executable, "--list-langs"],
                capture_output=True,
                text=True,
                timeout=15,
                creationflags=_subprocess_flags(),
            )
            languages: list[str] = []
            for line in (langs_proc.stdout or "").splitlines() + (langs_proc.stderr or "").splitlines():
                token = line.strip()
                if not token or token.lower().startswith("list of available") or ":" in token and " " in token:
                    continue
                if re.fullmatch(r"[A-Za-z0-9_\-]+", token):
                    languages.append(token)
            languages = sorted(set(languages))
            if version_proc.returncode != 0 and not version:
                return OcrAvailability(
                    available=False,
                    error=version_output.strip() or "Tesseract failed to start.",
                    executable=self.executable,
                )
            return OcrAvailability(
                available=True,
                version=version,
                languages=languages,
                executable=self.executable,
            )
        except Exception as exc:  # pragma: no cover - platform dependent
            return OcrAvailability(available=False, error=f"Tesseract probe failed: {exc}", executable=self.executable)

    def _load(self):
        if self._pytesseract is not None:
            return self._pytesseract
        avail = self.availability()
        if not avail.available:
            raise OCRUnavailableError(avail.error or OCRUnavailableError.default_message)
        try:
            import pytesseract
        except Exception as exc:  # pragma: no cover
            raise OCRUnavailableError(f"pytesseract is not installed: {exc}") from exc
        if self.executable:
            pytesseract.pytesseract.tesseract_cmd = self.executable
        self._pytesseract = pytesseract
        return pytesseract

    # -- language helpers ---------------------------------------------------
    def resolve_languages(self, requested: Optional[list[str]]) -> list[str]:
        avail = self.availability()
        if not avail.available:
            raise OCRUnavailableError(avail.error or OCRUnavailableError.default_message)
        wanted = [lang.strip() for lang in (requested or self.default_languages) if lang and lang.strip()]
        if not wanted:
            wanted = list(self.default_languages)
        missing = [lang for lang in wanted if lang not in avail.languages]
        if missing:
            raise InvalidConfigurationError(
                f"OCR language(s) not installed: {', '.join(missing)}. Installed languages: "
                f"{', '.join(avail.languages) or 'none'}.",
                details={"missing_languages": missing, "available_languages": avail.languages},
            )
        return wanted

    # -- OCR ----------------------------------------------------------------
    def recognize(
        self,
        image: np.ndarray,
        *,
        languages: Optional[list[str]] = None,
        psm: Optional[int] = None,
        timeout: Optional[float] = None,
    ) -> OcrPageResult:
        pytesseract = self._load()
        avail = self.availability()
        langs = self.resolve_languages(languages)
        lang_arg = "+".join(langs)
        page_seg_mode = int(psm if psm is not None else 3)
        config = f"--oem 1 --psm {page_seg_mode} -c preserve_interword_spaces=1"
        if image.ndim == 3 and image.shape[2] == 4:
            image = image[:, :, :3]
        if image.dtype != np.uint8:
            image = np.clip(image, 0, 255).astype(np.uint8)
        timeout_value = timeout if timeout and timeout > 0 else None
        try:
            data = pytesseract.image_to_data(
                image,
                lang=lang_arg,
                config=config,
                output_type=pytesseract.Output.DICT,
                timeout=timeout_value,
            )
        except RuntimeError as exc:
            message = str(exc)
            if "timeout" in message.lower():
                raise ExtractionError(f"OCR timed out after {timeout_value} seconds.") from exc
            raise ExtractionError(f"OCR failed: {message}") from exc
        except Exception as exc:
            # pytesseract raises TesseractError / TesseractNotFoundError
            raise ExtractionError(f"OCR failed: {exc}") from exc

        words: list[OcrWord] = []
        count = len(data.get("text", []))
        for i in range(count):
            text = (data["text"][i] or "").strip()
            if not text:
                continue
            try:
                conf_raw = float(data["conf"][i])
            except (TypeError, ValueError):
                conf_raw = -1.0
            if conf_raw < 0:
                continue  # structural rows (page/block/paragraph/line) have conf -1
            confidence = max(0.0, min(1.0, conf_raw / 100.0))
            words.append(
                OcrWord(
                    text=text,
                    x=float(data["left"][i]),
                    y=float(data["top"][i]),
                    width=float(data["width"][i]),
                    height=float(data["height"][i]),
                    confidence=round(confidence, 4),
                    block=int(data["block_num"][i]),
                    paragraph=int(data["par_num"][i]),
                    line=int(data["line_num"][i]),
                    word_index=int(data["word_num"][i]),
                )
            )
        height, width = image.shape[:2]
        return OcrPageResult(
            words=words,
            languages=lang_arg,
            engine="tesseract",
            engine_version=avail.version,
            psm=page_seg_mode,
            width=int(width),
            height=int(height),
        )

    def detect_orientation(
        self, image: np.ndarray, *, timeout: Optional[float] = None
    ) -> Optional[OcrOrientation]:
        """Detect 90-degree page orientation using Tesseract OSD.

        Returns ``None`` when OSD is unavailable or cannot decide. Callers must
        treat low-confidence OSD results conservatively.
        """
        avail = self.availability()
        if not avail.available or "osd" not in avail.languages:
            return None
        pytesseract = self._load()
        try:
            data = pytesseract.image_to_osd(
                image,
                config="--psm 0",
                output_type=pytesseract.Output.DICT,
                timeout=timeout,
            )
        except Exception:
            return None
        try:
            rotate = int(data.get("rotate", 0)) % 360
            orientation = int(data.get("orientation", 0))
            conf = float(data.get("orientation_conf", 0.0))
            script = data.get("script")
            script_conf_raw = data.get("script_conf")
            script_conf = float(script_conf_raw) if script_conf_raw is not None else None
        except (TypeError, ValueError):
            return None
        if rotate not in (0, 90, 180, 270):
            return None
        # OSD's "rotate" is the clockwise rotation needed to make the page upright.
        return OcrOrientation(
            rotate_clockwise_degrees=rotate,
            orientation_degrees=orientation,
            confidence=round(conf, 3),
            script=str(script) if script is not None else None,
            script_confidence=round(script_conf, 3) if script_conf is not None else None,
        )


_DEFAULT_ENGINES: dict[str, TesseractOcrEngine] = {}
_ENGINE_LOCK = threading.Lock()


def get_default_ocr_engine(executable: Optional[str], default_languages: list[str]) -> TesseractOcrEngine:
    """Reuse a lazily-probed OCR engine per executable path."""
    key = f"{executable or ''}|{','.join(default_languages)}"
    with _ENGINE_LOCK:
        engine = _DEFAULT_ENGINES.get(key)
        if engine is None:
            engine = TesseractOcrEngine(executable, default_languages=default_languages)
            _DEFAULT_ENGINES[key] = engine
        return engine
