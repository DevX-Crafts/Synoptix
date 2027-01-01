"""Request/response schemas for the REST API."""

from __future__ import annotations

from typing import Any, Literal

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
    ocr_engine: str | None = None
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
    width: int | None = None
    height: int | None = None
    rotation: int | None = 0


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
    width: int | None = None
    height: int | None = None
    page_width: int | None = None
    page_height: int | None = None
    created_at: str
    status: str = "ready"
    file_url: str | None = None
    preview_url: str | None = None
    warnings: list[str] = Field(default_factory=list)


class PreprocessingOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deskew: bool | None = None
    denoise: bool | None = None
    contrast_enhance: bool | None = None
    binarize: bool | None = None
    auto_rotate: bool | None = None
    upscale: bool | None = None


class ExtractionOptions(BaseModel):
    model_config = ConfigDict(extra="allow")

    languages: list[str] | None = None
    pages: list[int] | None = None
    extract_text: bool | None = None
    extract_tables: bool | None = None
    extract_charts: bool | None = None
    extract_structure: bool | None = None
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
    document_filename: str | None = None
    status: JobStatus
    progress: float = 0.0
    stage: str | None = None
    message: str | None = None
    error: str | None = None
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    created_at: str
    updated_at: str
    started_at: str | None = None
    completed_at: str | None = None
    duration_ms: float | None = None
    config: EffectiveExtractionConfig | None = None


class ExportRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    job_id: str | None = None
    document_id: str | None = None
    format: ExportFormat = "json"
    include_evidence: bool = True
    data: dict[str, Any] | None = None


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
    details: dict[str, Any] | None = None


class CancelResponse(BaseModel):
    job_id: str
    document_id: str
    status: JobStatus
    message: str
