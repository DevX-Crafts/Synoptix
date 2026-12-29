"""Request/response schemas for the REST API."""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

ExtractionType = Literal["auto", "full", "text", "table", "chart"]
ExportFormat = Literal["json", "csv", "xlsx", "markdown"]
JobStatus = Literal["queued", "processing", "completed", "failed", "cancelled"]


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "synoptix-engine"
    version: str
    uptime_seconds: float
    ocr_available: bool = False
    ocr_engine: Optional[str] = None
    ocr_languages: list[str] = Field(default_factory=list)
    data_dir_writable: bool = True


class CapabilitiesResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    status: str = "ok"
    service: str = "synoptix-engine"
    version: str
    supported_formats: list[str]
    export_formats: list[str]
    extraction_types: list[str]
    ocr_engine: str = "tesseract"
    ocr_available: bool
    ocr_languages: list[str] = Field(default_factory=list)
    default_ocr_languages: list[str] = Field(default_factory=list)
    max_file_size_bytes: int
    max_upload_mb: float
    max_image_pixels: int
    max_pdf_pages: int
    pdf_analysis_dpi: int
    coordinate_space: str = "normalized"
    provenance_categories: list[str] = Field(default_factory=list)
    features: dict[str, Any] = Field(default_factory=dict)
    limits: dict[str, Any] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)


class DocumentPageDescriptor(BaseModel):
    page: int
    width: Optional[int] = None
    height: Optional[int] = None
    rotation: Optional[int] = 0


class DocumentResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    document_id: str
    filename: str
    name: str
    mime_type: str
    size_bytes: int
    sha256: str
    kind: str  # image | pdf
    page_count: int
    pages: list[DocumentPageDescriptor] = Field(default_factory=list)
    width: Optional[int] = None
    height: Optional[int] = None
    page_width: Optional[int] = None
    page_height: Optional[int] = None
    created_at: str
    status: str = "ready"
    file_url: Optional[str] = None
    preview_url: Optional[str] = None
    warnings: list[str] = Field(default_factory=list)


class PreprocessingOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deskew: Optional[bool] = None
    denoise: Optional[bool] = None
    contrast_enhance: Optional[bool] = None
    binarize: Optional[bool] = None
    auto_rotate: Optional[bool] = None
    upscale: Optional[bool] = None


class ExtractionOptions(BaseModel):
    model_config = ConfigDict(extra="allow")

    languages: Optional[list[str]] = None
    pages: Optional[list[int]] = None
    extract_text: Optional[bool] = None
    extract_tables: Optional[bool] = None
    extract_charts: Optional[bool] = None
    extract_structure: Optional[bool] = None
    preprocessing: PreprocessingOptions = Field(default_factory=PreprocessingOptions)
    advanced: dict[str, Any] = Field(default_factory=dict)


class CreateExtractionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1)
    extraction_type: ExtractionType = "auto"
    options: ExtractionOptions = Field(default_factory=ExtractionOptions)


class EffectiveExtractionConfig(BaseModel):
    """Fully resolved extraction configuration reported in job status and result metadata."""

    extraction_type: str
    pages: list[int]
    total_pages: int
    extract_text: bool
    extract_tables: bool
    extract_charts: bool
    extract_structure: bool
    languages: list[str]
    pdf_dpi: int
    preprocessing: dict[str, Any]
    advanced: dict[str, Any]


class ExtractionJobResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    job_id: str
    id: str
    document_id: str
    document_filename: Optional[str] = None
    status: JobStatus
    progress: float = 0.0
    stage: Optional[str] = None
    message: Optional[str] = None
    error: Optional[str] = None
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    created_at: str
    updated_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    duration_ms: Optional[float] = None
    config: Optional[EffectiveExtractionConfig] = None


class ExportRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    job_id: Optional[str] = None
    document_id: Optional[str] = None
    format: ExportFormat = "json"
    include_evidence: bool = True
    data: Optional[dict[str, Any]] = None


class ExportResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    export_id: str
    format: str
    export_format: str
    filename: str
    mime_type: str
    content_type: str
    content: str
    encoding: str  # utf-8 | base64
    size_bytes: int
    download_url: str
    created_at: str


class ErrorResponse(BaseModel):
    detail: str
    code: str
    message: str
    errors: list[Any] = Field(default_factory=list)
    details: Optional[dict[str, Any]] = None


class CancelResponse(BaseModel):
    job_id: str
    document_id: str
    status: JobStatus
    message: str
