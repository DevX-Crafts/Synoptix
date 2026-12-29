"""Pydantic-free models for extraction pipeline using dataclasses."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime


@dataclass
class BoundingBox:
    """A 2D bounding box [x, y, width, height] in document coordinates."""
    x: float = 0.0
    y: float = 0.0
    width: float = 1.0
    height: float = 1.0

    def to_dict(self) -> Dict[str, float]:
        return {"x": self.x, "y": self.y, "width": self.width, "height": self.height}


@dataclass
class ElementId:
    """Unique identifier for an extracted element."""
    id: str
    element_type: str
    source_document_id: str
    page_number: int
    bounding_box: BoundingBox
    original_value: str
    normalized_value: Optional[str] = None
    extraction_method: str = ""
    confidence: Optional[float] = None
    provenance: str = "extracted"
    warnings: List[str] = field(default_factory=list)
    supporting_evidence: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "type": self.element_type,
            "source_document_id": self.source_document_id,
            "page": self.page_number,
            "bbox": self.bounding_box.to_dict(),
            "original_value": self.original_value,
            "normalized_value": self.normalized_value,
            "extraction_method": self.extraction_method,
            "confidence": self.confidence,
            "provenance": self.provenance,
            "warnings": self.warnings,
            "supporting_evidence": self.supporting_evidence,
        }


@dataclass
class ExtractionRequest:
    """Request to extract data from a document."""
    document_id: str
    file_path: str
    extraction_config: Optional[Dict[str, Any]] = None


@dataclass
class ExtractionResult:
    """Result of a document extraction job."""
    request_id: str
    document_id: str
    status: str = "queued"
    created_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    elements: List[ElementId] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    job_metrics: Optional[Dict[str, Any]] = None