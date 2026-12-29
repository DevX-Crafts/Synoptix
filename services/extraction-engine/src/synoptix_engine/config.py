"""Runtime configuration for the Synoptix extraction engine.

All settings are local-first: no cloud endpoints, credentials or paid APIs are used.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int, *, minimum: int = 0, maximum: Optional[int] = None) -> int:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    value = max(minimum, value)
    if maximum is not None:
        value = min(maximum, value)
    return value


def _env_float(name: str, default: float, *, minimum: float = 0.0) -> float:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return max(minimum, value)


def default_tesseract_cmd() -> Optional[str]:
    """Locate a local Tesseract binary without downloading anything."""
    env = os.environ.get("SYNOPTIX_TESSERACT_CMD")
    if env and Path(env).exists():
        return env
    found = shutil.which("tesseract")
    if found:
        return found
    candidates = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        "/usr/bin/tesseract",
        "/usr/local/bin/tesseract",
        "/opt/homebrew/bin/tesseract",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    return None


@dataclass
class Settings:
    """Effective engine configuration."""

    data_dir: Path = field(default_factory=lambda: Path(tempfile.gettempdir()) / "synoptix-engine")
    max_upload_bytes: int = 100 * 1024 * 1024
    max_image_pixels: int = 120_000_000
    max_pdf_pages: int = 2000
    max_workers: int = 2
    pdf_dpi: int = 200
    image_analysis_dpi: int = 200
    tesseract_cmd: Optional[str] = None
    ocr_default_languages: tuple[str, ...] = ("eng",)
    ocr_timeout_seconds: float = 120.0
    ocr_psm: int = 3
    auto_rotate: bool = True
    enable_cors: bool = True
    export_ttl_seconds: int = 3600
    retention_hours: float = 24.0
    max_jobs_retained: int = 200
    log_level: str = "INFO"
    # Benchmark / tests may disable OCR entirely to exercise native-only paths.
    ocr_enabled: bool = True

    def __post_init__(self) -> None:
        self.data_dir = Path(self.data_dir)
        if not self.tesseract_cmd:
            self.tesseract_cmd = default_tesseract_cmd()
        self.documents_dir = self.data_dir / "documents"  # type: ignore[attr-defined]
        self.exports_dir = self.data_dir / "exports"  # type: ignore[attr-defined]
        self.tmp_dir = self.data_dir / "tmp"  # type: ignore[attr-defined]
        self.max_upload_bytes = max(1024, int(self.max_upload_bytes))
        self.max_workers = max(1, int(self.max_workers))
        self.pdf_dpi = max(96, min(400, int(self.pdf_dpi)))
        self.ocr_timeout_seconds = max(5.0, float(self.ocr_timeout_seconds))

    @classmethod
    def from_env(cls, **overrides: object) -> "Settings":
        cpu = os.cpu_count() or 2
        default_workers = max(1, min(4, cpu // 2))
        default_languages = tuple(
            lang.strip()
            for lang in os.environ.get("SYNOPTIX_OCR_LANGUAGES", "eng").split(",")
            if lang.strip()
        ) or ("eng",)
        settings = cls(
            data_dir=Path(os.environ.get("SYNOPTIX_DATA_DIR") or (Path(tempfile.gettempdir()) / "synoptix-engine")),
            max_upload_bytes=_env_int("SYNOPTIX_MAX_UPLOAD_MB", 100, minimum=1) * 1024 * 1024,
            max_image_pixels=_env_int("SYNOPTIX_MAX_IMAGE_PIXELS", 120_000_000, minimum=1_000_000),
            max_pdf_pages=_env_int("SYNOPTIX_MAX_PDF_PAGES", 2000, minimum=1),
            max_workers=_env_int("SYNOPTIX_MAX_WORKERS", default_workers, minimum=1, maximum=32),
            pdf_dpi=_env_int("SYNOPTIX_PDF_DPI", 200, minimum=96, maximum=400),
            tesseract_cmd=os.environ.get("SYNOPTIX_TESSERACT_CMD") or default_tesseract_cmd(),
            ocr_default_languages=default_languages,
            ocr_timeout_seconds=_env_float("SYNOPTIX_OCR_TIMEOUT_SECONDS", 120.0, minimum=5.0),
            ocr_psm=_env_int("SYNOPTIX_OCR_PSM", 3, minimum=0, maximum=13),
            auto_rotate=_env_bool("SYNOPTIX_AUTO_ROTATE", True),
            enable_cors=_env_bool("SYNOPTIX_ENABLE_CORS", True),
            export_ttl_seconds=_env_int("SYNOPTIX_EXPORT_TTL_SECONDS", 3600, minimum=30),
            retention_hours=_env_float("SYNOPTIX_RETENTION_HOURS", 24.0, minimum=0.0),
            max_jobs_retained=_env_int("SYNOPTIX_MAX_JOBS_RETAINED", 200, minimum=10),
            log_level=os.environ.get("SYNOPTIX_LOG_LEVEL", "INFO"),
            ocr_enabled=_env_bool("SYNOPTIX_OCR_ENABLED", True),
        )
        for key, value in overrides.items():
            if hasattr(settings, key) and value is not None:
                setattr(settings, key, value)
        settings.__post_init__()
        return settings

    def ensure_dirs(self) -> None:
        for directory in (self.data_dir, self.documents_dir, self.exports_dir, self.tmp_dir):
            Path(directory).mkdir(parents=True, exist_ok=True)

    def describe(self) -> dict[str, object]:
        return {
            "data_dir": str(self.data_dir),
            "max_upload_bytes": self.max_upload_bytes,
            "max_image_pixels": self.max_image_pixels,
            "max_pdf_pages": self.max_pdf_pages,
            "max_workers": self.max_workers,
            "pdf_dpi": self.pdf_dpi,
            "ocr_default_languages": list(self.ocr_default_languages),
            "ocr_timeout_seconds": self.ocr_timeout_seconds,
            "ocr_psm": self.ocr_psm,
            "auto_rotate": self.auto_rotate,
            "ocr_enabled": self.ocr_enabled,
            "export_ttl_seconds": self.export_ttl_seconds,
            "retention_hours": self.retention_hours,
        }


def platform_summary() -> dict[str, object]:
    return {
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "cpu_count": os.cpu_count() or 0,
    }
