"""Shared utilities for geometry, identifiers, numbers, text and timing."""

from .geometry import Box, box_from_xyxy, box_from_points, iou
from .ids import new_id, short_id
from .numbers import parse_number, ParsedNumber
from .text import collapse_whitespace, normalize_unicode

__all__ = [
    "Box",
    "box_from_xyxy",
    "box_from_points",
    "iou",
    "new_id",
    "short_id",
    "parse_number",
    "ParsedNumber",
    "collapse_whitespace",
    "normalize_unicode",
]
