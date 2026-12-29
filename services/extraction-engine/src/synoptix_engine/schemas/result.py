"""Structured extraction result schemas (GET /api/v1/extractions/{job_id}/result)."""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

from .common import BBox, CoordinateSystemDescription, ElementBase


class TextWordResult(BaseModel):
    model_config = ConfigDict(extra="allow")

    index: int
    text: str
    original_text: str
    bbox: BBox
    bbox_pixels: BBox
    confidence: Optional[float] = None
    source: str  # native | ocr
    method: str
    provenance: str = "extracted"


class TextLineResult(ElementBase):
    text: str
    source: str  # native | ocr
    words: list[TextWordResult] = Field(default_factory=list)
    font_size_px: Optional[float] = None
    is_bold: Optional[bool] = None


class StructureBlockResult(ElementBase):
    text: str
    level: Optional[int] = None
    list_style: Optional[str] = None
    items: list[str] = Field(default_factory=list)
    line_ids: list[str] = Field(default_factory=list)


class TableCellResult(BaseModel):
    model_config = ConfigDict(extra="allow")

    row: int
    col: int
    row_span: int = 1
    col_span: int = 1
    value: str
    original_value: str
    normalized_value: str
    numeric_value: Optional[float] = None
    data_type: str = "empty"  # text | number | percent | currency | empty
    is_header: bool = False
    bbox: Optional[BBox] = None
    bbox_pixels: Optional[BBox] = None
    confidence: Optional[float] = None
    provenance: str = "extracted"
    method: str = ""


class TableResult(ElementBase):
    rows: list[list[str]] = Field(default_factory=list)
    original_rows: list[list[str]] = Field(default_factory=list)
    column_headers: list[str] = Field(default_factory=list)
    col_headers: list[str] = Field(default_factory=list)
    row_headers: list[str] = Field(default_factory=list)
    header_rows: int = 0
    header_cells: list[list[str]] = Field(default_factory=list)
    cells: list[TableCellResult] = Field(default_factory=list)
    row_count: int = 0
    column_count: int = 0
    structure_confidence: Optional[float] = None
    strategy: str = ""  # ruled_pdf_vectors | ruled_image_grid | borderless_word_cluster
    text_source: str = "native"  # native | ocr


class ChartPointResult(BaseModel):
    model_config = ConfigDict(extra="allow")

    label: Optional[str] = None
    x: Optional[float] = None
    y: Optional[float] = None
    pixel: Optional[dict[str, float]] = None
    bbox: Optional[BBox] = None
    estimated: bool = True
    confidence: Optional[float] = None


class ChartSeriesResult(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str
    values: list[Optional[float]] = Field(default_factory=list)
    estimated: list[bool] = Field(default_factory=list)
    points: list[ChartPointResult] = Field(default_factory=list)
    color: Optional[list[int]] = None
    unit: Optional[str] = None


class ChartResult(ElementBase):
    chart_type: str = "unsupported"
    extraction_status: str = "uncertain"  # extracted | uncertain | unsupported
    title: Optional[str] = None
    labels: list[str] = Field(default_factory=list)
    series: list[ChartSeriesResult] = Field(default_factory=list)
    axis_labels: dict[str, Optional[str]] = Field(default_factory=lambda: {"x": None, "y": None})
    tick_labels: dict[str, list[dict[str, Any]]] = Field(default_factory=lambda: {"x": [], "y": []})
    units: dict[str, Optional[str]] = Field(default_factory=lambda: {"x": None, "y": None})
    legends: list[dict[str, Any]] = Field(default_factory=list)
    axis_calibration: dict[str, Any] = Field(default_factory=dict)


class EvidenceRecord(BaseModel):
    """Flat provenance record for one extracted element."""

    model_config = ConfigDict(extra="allow")

    id: str
    element_id: str
    element_type: str
    type: str
    source_document_id: str
    page: int
    bbox: BBox
    bbox_pixels: BBox
    original_value: Optional[str] = None
    normalized_value: Optional[str] = None
    method: str
    extraction_method: str
    confidence: Optional[float] = None
    provenance: str
    warnings: list[str] = Field(default_factory=list)
    supporting_evidence: list[dict] = Field(default_factory=list)


class PreprocessingReport(BaseModel):
    steps: list[dict[str, Any]] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)


class PageResult(BaseModel):
    model_config = ConfigDict(extra="allow")

    page: int
    width: int
    height: int
    dpi: float
    width_pt: Optional[float] = None
    height_pt: Optional[float] = None
    rotation: int = 0
    source: str  # image | digital | scanned | blank
    text_source: str  # native | ocr | none
    native_text_chars: int = 0
    ocr_word_count: int = 0
    word_count: int = 0
    line_count: int = 0
    table_count: int = 0
    chart_count: int = 0
    block_count: int = 0
    preprocessing: PreprocessingReport = Field(default_factory=PreprocessingReport)
    warnings: list[str] = Field(default_factory=list)


class ExtractionResult(BaseModel):
    model_config = ConfigDict(extra="allow")

    job_id: str
    document_id: str
    status: str = "completed"
    engine_version: str
    coordinate_space: str = "normalized"
    coordinate_system: CoordinateSystemDescription = Field(default_factory=CoordinateSystemDescription)
    page_width: int = 0
    page_height: int = 0
    pages: list[PageResult] = Field(default_factory=list)
    duration_ms: float = 0.0
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    text: list[TextLineResult] = Field(default_factory=list)
    blocks: list[StructureBlockResult] = Field(default_factory=list)
    tables: list[TableResult] = Field(default_factory=list)
    charts: list[ChartResult] = Field(default_factory=list)
    evidence: list[EvidenceRecord] = Field(default_factory=list)
    elements: list[EvidenceRecord] = Field(default_factory=list)
