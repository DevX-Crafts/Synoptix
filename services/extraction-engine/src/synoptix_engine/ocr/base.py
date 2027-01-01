"""OCR engine interface and value objects."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

import numpy as np


@dataclass
class OcrAvailability:
    available: bool
    engine: str = "tesseract"
    version: str | None = None
    languages: list[str] = field(default_factory=list)
    error: str | None = None
    executable: str | None = None


@dataclass
class OcrWord:
    """One recognized word in the coordinate space of the image passed to OCR."""

    text: str
    x: float
    y: float
    width: float
    height: float
    confidence: float | None  # 0..1 as reported by the engine
    block: int
    paragraph: int
    line: int
    word_index: int


@dataclass
class OcrPageResult:
    words: list[OcrWord]
    languages: str
    engine: str
    engine_version: str | None = None
    psm: int = 3
    width: int = 0
    height: int = 0


@dataclass
class OcrOrientation:
    rotate_clockwise_degrees: int
    orientation_degrees: int
    confidence: float
    script: str | None = None
    script_confidence: float | None = None


class OcrEngine(Protocol):
    def availability(self) -> OcrAvailability: ...

    def recognize(
        self,
        image: np.ndarray,
        *,
        languages: list[str] | None = None,
        psm: int | None = None,
        timeout: float | None = None,
    ) -> OcrPageResult: ...

    def detect_orientation(self, image: np.ndarray, *, timeout: float | None = None) -> OcrOrientation | None: ...
