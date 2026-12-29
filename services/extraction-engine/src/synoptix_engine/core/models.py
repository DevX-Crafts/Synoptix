"""Plain Python models for extraction pipeline - no pydantic, no dataclasses."""

from __future__ import annotations
from typing import Dict, List, Optional, Any


class BoundingBox:
    """A 2D bounding box [x, y, width, height] in document coordinates."""

    def __init__(self, x: float = 0.0, y: float = 0.0, width: float = 1.0, height: float = 1.0):
        self.x = x
        self.y = y
        self.width = width
        self.height = height

    def to_dict(self) -> Dict[str, float]:
        return {"x": self.x, "y": self.y, "width": self.width, "height": self.height}


class ElementId:
    """Unique identifier for an extracted element."""

    def __init__(
        self,
        id: str,
        element_type: str,
        source_document_id: str,
        page_number: int,
        bounding_box: BoundingBox,
        original_value: str,
        normalized_value: Optional[str] = None,
        extraction_method: str = "",
        confidence: Optional[float] = None,
        provenance: str = "extracted",
        warnings: Optional[List[str]] = None,
        supporting_evidence: Optional[List[Dict[str, Any]]] = None,
    ):
        self.id = id
        self.element_type = element_type
        self.source_document_id = source_document_id
        self.page_number = page_number
        self.bounding_box = bounding_box
        self.original_value = original_value
        self.normalized_value = normalized_value
        self.extraction_method = extraction_method
        self.confidence = confidence
        self.provenance = provenance
        self.warnings = warnings if warnings is not None else []
        self.supporting_evidence = supporting_evidence if supporting_evidence is not None else []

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


class ExtractionRequest:
    """Request to extract data from a document."""

    def __init__(
        self,
        document_id: str,
        file_path: str,
        extraction_config: Optional[Dict[str, Any]] = None,
    ):
        self.document_id = document_id
        self.file_path = file_path
        self.extraction_config = extraction_config


class ExtractionResult:
    """Result of a document extraction job."""

    def __init__(
        self,
        request_id: str,
        document_id: str,
        status: str = "queued",
    ):
        import datetime
        self.request_id = request_id
        self.document_id = document_id
        self.status = status
        self.created_at = datetime.datetime.utcnow()
        self.completed_at: Optional[Any] = None
        self.elements: List[ElementId] = []
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.job_metrics: Optional[Dict[str, Any]] = None


class ExtractionJobManager:
    """Simple local job manager for tracking extraction jobs."""

    def __init__(self):
        self._jobs: Dict[str, ExtractionResult] = {}

    def get_job(self, job_id: str) -> Optional[ExtractionResult]:
        """Get job status by ID."""
        return self._jobs.get(job_id)

    def update_job(
        self,
        job_id: str,
        status: str,
        **updates: Any,
    ) -> None:
        """Update job status and metadata."""
        job = self._jobs.get(job_id)
        if job:
            job.status = status
            for key, value in updates.items():
                setattr(job, key, value)

    def create_job(self, request_id: str, document_id: str) -> str:
        """Create a new extraction job. Returns job_id."""
        job_id = f"job_{request_id}"
        result = ExtractionResult(
            request_id=request_id,
            document_id=document_id,
            status="queued",
        )
        self._jobs[job_id] = result
        return job_id

    def cancel_job(self, job_id: str) -> bool:
        """Cancel a running job."""
        job = self._jobs.get(job_id)
        if job and job.status not in ("completed", "failed", "cancelled"):
            job.status = "cancelled"
            return True
        return False