"""Local OCR engines."""

from .base import OcrAvailability, OcrEngine, OcrPageResult, OcrWord
from .tesseract import TesseractOcrEngine, get_default_ocr_engine

__all__ = [
    "OcrAvailability",
    "OcrEngine",
    "OcrPageResult",
    "OcrWord",
    "TesseractOcrEngine",
    "get_default_ocr_engine",
]
