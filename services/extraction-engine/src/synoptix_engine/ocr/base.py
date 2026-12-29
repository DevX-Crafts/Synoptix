"""OCR engine interface and value objects."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Protocol

import numpy as np


@dataclass
class OcrAvailability:
    available: bool
    engine: str = "tesseract"
    version: Optional[str] = None
    languages: list[str] = field(default_factory=list)
    error: Optional[str] = None
    executable: Optional[str] = None


@dataclass
class OcrWord:
    """One recognized word in the coordinate space of the image passed to OCR."""

    text: str
    x: float
    y: float
    width: float
    height: float
    confidence: Optional[float]  # 0..1 as reported by the engine
    block: int
    paragraph: int
    line: int
    word_index: int


@dataclass
class OcrPageResult:
    words: list[OcrWord]
    languages: str
    engine: str
    engine_version: Optional[str] = None
    psm: int = 3
    width: int = 0
    height: int = 0


@dataclass
class OcrOrientation:
    rotate_clockwise_degrees: int
    orientation_degrees: int
    confidence: float
    script: Optional[str] = None
    script_confidence: Optional[float] = None


class OcrEngine(Protocol):
    def availability(self) -> OcrAvailability: ...

    def recognize(
        self,
        image: np.ndarray,
        *,
        languages: Optional[list[str]] = None,
        psm: Optional[int] = None,
        timeout: Optional[float] = None,
    ) -> OcrPageResult: ...

    def detect_orientation(self, image: np.ndarray, *, timeout: Optional[float] = None) -> Optional[OcrOrientation]: ...
