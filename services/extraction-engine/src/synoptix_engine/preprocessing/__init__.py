"""Characteristic-driven, non-destructive image preprocessing."""

from .analysis import ImageMetrics, analyze_image, estimate_skew_angle
from .operations import (
    AffineTransform,
    PreprocessedImage,
    PreprocessRequest,
    prepare_for_ocr,
    rotate_image_clockwise,
)

__all__ = [
    "AffineTransform",
    "ImageMetrics",
    "PreprocessedImage",
    "PreprocessRequest",
    "analyze_image",
    "estimate_skew_angle",
    "prepare_for_ocr",
    "rotate_image_clockwise",
]
