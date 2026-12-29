"""Internal extraction models shared by OCR, PDF, and table processing."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import RLock
from typing import Any, Optional

from synoptix_engine.utilities.geometry import Box


@dataclass
class BoundingBox:
    x: float = 0.0
    y: float = 0.0
    width: float = 0.0
    height: float = 0.0

    def to_dict(self) -> dict[str, float]:
        return {"x": self.x, "y": self.y, "width": self.width, "height": self.height}


@dataclass
class Word:
    text: str
    box: Box
    confidence: Optional[float] = None
    source: str = "ocr"
    method: str = "tesseract"
    block: int = 0
    paragraph: int = 0
    line: int = 0
    order: int = 0
    font_size: Optional[float] = None
    is_bold: Optional[bool] = None
    bold_fraction: Optional[float] = None


@dataclass
class TextLine:
    page: int
    text: str
    box: Box
    words: list[Word] = field(default_factory=list)
    confidence: Optional[float] = None
    source: str = "ocr"
    method: str = "tesseract"
    block: int = 0
    paragraph: int = 0
    line: int = 0
    order: int = 0
    font_size: Optional[float] = None
    is_bold: Optional[bool] = None
    id: str = ""


@dataclass
class RawCell:
    row: int
    col: int
    row_span: int = 1
    col_span: int = 1
    original_text: str = ""
    normalized_text: str = ""
    box: Optional[Box] = None
    confidence: Optional[float] = None
    text_source: str = "ocr"
    word_ids: list[str] = field(default_factory=list)
    style_bold: Optional[float] = None
    font_size: Optional[float] = None


@dataclass
class RawTable:
    page: int
    box: Box
    cells: list[RawCell]
    num_rows: int
    num_cols: int
    method: str
    strategy: str
    text_source: str = "ocr"
    provenance: str = "extracted"
    warnings: list[str] = field(default_factory=list)
    structure_confidence: Optional[float] = None
    supporting_evidence: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class ElementId:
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
    warnings: list[str] = field(default_factory=list)
    supporting_evidence: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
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
    document_id: str
    file_path: str
    extraction_config: Optional[dict[str, Any]] = None


@dataclass
class JobRecord:
    request_id: str
    document_id: str
    status: str = "queued"
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    progress: float = 0.0
    stage: Optional[str] = None
    message: Optional[str] = None
    error: Optional[str] = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    elements: list[ElementId] = field(default_factory=list)
    job_metrics: Optional[dict[str, Any]] = None
    result: Any = None

    @property
    def job_id(self) -> str:
        return f"job_{self.request_id}"


class ExtractionJobManager:
    """Thread-safe in-memory job state manager; document bytes remain on disk."""

    _FINAL = {"completed", "failed", "cancelled"}

    def __init__(self) -> None:
        self._jobs: dict[str, JobRecord] = {}
        self._lock = RLock()

    def get_job(self, job_id: str) -> Optional[JobRecord]:
        with self._lock:
            return self._jobs.get(job_id)

    def create_job(self, request_id: str, document_id: str) -> str:
        job_id = f"job_{request_id}"
        with self._lock:
            self._jobs[job_id] = JobRecord(request_id=request_id, document_id=document_id)
        return job_id

    def update_job(self, job_id: str, status: str, **updates: Any) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job.status in self._FINAL:
                return False
            job.status = status
            job.updated_at = datetime.now(timezone.utc)
            for key, value in updates.items():
                if hasattr(job, key):
                    setattr(job, key, value)
            if status == "processing" and job.started_at is None:
                job.started_at = datetime.now(timezone.utc)
            if status in self._FINAL:
                job.completed_at = datetime.now(timezone.utc)
            return True

    def cancel_job(self, job_id: str) -> bool:
        return self.update_job(job_id, "cancelled")

    def jobs_for_document(self, document_id: str) -> list[JobRecord]:
        with self._lock:
            return [job for job in self._jobs.values() if job.document_id == document_id]


__all__ = [
    "BoundingBox",
    "ElementId",
    "ExtractionJobManager",
    "ExtractionRequest",
    "JobRecord",
    "RawCell",
    "RawTable",
    "TextLine",
    "Word",
]
