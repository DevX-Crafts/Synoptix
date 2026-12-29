"""Pydantic models for extraction pipeline."""

from __future__ import annotations

from pydantic import Field, BaseModel
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime


class BoundingBox(BaseModel):
    """A 2D bounding box [x, y, width, height] in document coordinates."""
    x: float = Field(..., ge=0, description="Left coordinate")
    y: float = Field(_, ge=0, description="Top coordinate")
    width: float = Field(_, gt=0, description="Width")
    height: float = Field(_, gt=0, description="Height")


class ElementId(BaseModel):
    """Unique identifier for an extracted element."""
    id: str = Field(..., description="Unique element ID")
    element_type: str = Field(..., description="Type of element")
    source_document_id: str = Field(..., description="Source document identifier")
    page_number: int = Field(..., description="Page number (1-indexed)")
    bounding_box: BoundingBox = Field(..., description="Bounding box in document coords")
    original_value: str = Field(..., description="Original extracted value")
    normalized_value: Optional[str] = Field(
        None, description="Normalized value, if applicable"
    )
    extraction_method: str = Field(
        ..., description="Method used for extraction"
    )
    confidence: Optional[float] = Field(
        None, description="Confidence score, when available"
    )
    provenance: Literal[
        "measured", "extracted", "estimated", "hypothesis", "unknown"
    ] = Field(
        "extracted", description="Provenance classification"
    )
    warnings: List[str] = Field(
        default_factory=list, description="Extraction warnings"
    )
    supporting_evidence: List[Dict[str, Any]] = Field(
        default_factory=list, description="Supporting evidence artifacts"
    )


class ExtractionRequest(BaseModel):
    """Request to extract data from a document."""
    document_id: str = Field(..., description="Unique document identifier")
    file_path: str = Field(..., description="Path to the document file")
    extraction_config: Optional[Dict[str, Any]] = Field(
        None, description="Optional extraction configuration"
    )


class ExtractionResult(BaseModel):
    """Result of a document extraction job."""
    request_id: str = Field(..., description="Original request ID")
    document_id: str = Field(..., description="Document identifier")
    status: Literal["queued", "processing", "completed", "failed", "cancelled"] = Field(
        "queued", description="Job status"
    )
    created_at: datetime = Field(
        default_factory=datetime.utcnow, description="Creation timestamp"
    )
    completed_at: Optional[datetime] = Field(
        None, description="Completion timestamp"
    )
    elements: List[ElementId] = Field(
        default_factory=list, description="Extracted elements"
    )
    errors: List[str] = Field(
        default_factory=list, description="Error messages"
    )
    warnings: List[str] = Field(
        default_factory=list, description="Job warnings"
    )
    job_metrics: Optional[Dict[str, Any]] = Field(
        None, description="Processing metrics (time, memory, etc.)"
    )


class ElementType(str, Literal[
    "text", "table", "chart", "heading", "paragraph", "list",
    "caption", "image", "figure"
]):
    """Supported element types for extraction."""


class Provenance(str, Literal[
    "measured", "extracted", "estimated", "hypothesis", "unknown"
]):
    """Provenance classification for extracted values."""