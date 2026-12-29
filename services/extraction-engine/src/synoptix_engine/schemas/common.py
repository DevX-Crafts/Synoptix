"""Shared schema primitives: provenance, confidence, bounding boxes, timestamps."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class Provenance(str, Enum):
    """How a value came to be.

    * measured    — a direct measurement of the source artifact (e.g. pixel geometry).
    * extracted   — read from the source (native PDF text) or recognized from pixels (OCR).
    * estimated   — reconstructed indirectly (e.g. chart values derived from pixels).
    * hypothesis  — inferred by a heuristic (e.g. borderless table structure, uncertain chart).
    * unknown     — origin could not be established.
    """

    MEASURED = "measured"
    EXTRACTED = "extracted"
    ESTIMATED = "estimated"
    HYPOTHESIS = "hypothesis"
    UNKNOWN = "unknown"


PROVENANCE_VALUES = [item.value for item in Provenance]


class BBox(BaseModel):
    """Axis-aligned box. Normalized boxes are [0, 1] page fractions; pixel boxes are reference pixels."""

    model_config = ConfigDict(extra="forbid")

    x: float
    y: float
    width: float
    height: float


class CoordinateSystemDescription(BaseModel):
    space: str = "normalized"
    origin: str = "top-left"
    units: str = "fraction of the page's upright reference width/height (0..1)"
    rotation: str = "PDF page rotation and image EXIF orientation are applied to the reference page"
    pixel_reference: str = "pages[].width and pages[].height are pixels of the page's upright analysis render"
    confidence_scale: str = "0..1, or null when the underlying method has no meaningful confidence"
    note: str = (
        "Every element carries its normalized 'bbox' plus 'bbox_pixels' in the reference render. "
        "Pages are never rescaled between the reference render and the stored preview except for display."
    )


def utc_now_iso() -> str:
    """ISO-8601 UTC timestamp with a Z suffix."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def clamp_confidence(value: Optional[float]) -> Optional[float]:
    """Clamp confidence to [0, 1]; return None for missing values (never invent one)."""
    if value is None:
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    if numeric != numeric:  # NaN
        return None
    return round(min(1.0, max(0.0, numeric)), 4)


class ElementBase(BaseModel):
    """Universal evidence fields supported by every extracted element."""

    model_config = ConfigDict(extra="allow")

    id: str
    element_type: str
    type: str  # alias of element_type for generic clients
    source_document_id: str
    page: int = Field(ge=1)
    bbox: BBox
    bbox_pixels: BBox
    original_value: Optional[str] = None
    normalized_value: Optional[str] = None
    extraction_method: str
    method: str
    confidence: Optional[float] = None
    provenance: str = Provenance.EXTRACTED.value
    warnings: list[str] = Field(default_factory=list)
    supporting_evidence: list[dict] = Field(default_factory=list)
    reading_order: int = 0
