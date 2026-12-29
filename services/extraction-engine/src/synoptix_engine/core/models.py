"""Internal pipeline models (plain dataclasses, independent of the wire schemas)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Optional

import numpy as np

from synoptix_engine.utilities.geometry import Box


@dataclass
class Word:
    """A recognized or natively extracted word in reference page pixels."""

    text: str
    box: Box
    confidence: Optional[float]
    source: str  # native | ocr
    method: str
    block: int = 0
    paragraph: int = 0
    line: int = 0
    order: int = 0
    font_size: Optional[float] = None  # px (native: font size * dpi/72)
    is_bold: Optional[bool] = None
    bold_fraction: Optional[float] = None


@dataclass
class TextLine:
    page: int
    text: str
    box: Box
    words: list[Word]
    confidence: Optional[float]
    source: str
    method: str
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
    text_source: str = "native"
    word_ids: list[int] = field(default_factory=list)
    style_bold: Optional[float] = None  # fraction of bold words in the cell (native PDFs only)
    font_size: Optional[float] = None  # median font size in reference px (native PDFs only)


@dataclass
class RawTable:
    page: int
    box: Box
    cells: list[RawCell]
    num_rows: int
    num_cols: int
    method: str
    strategy: str  # ruled_pdf_vectors | ruled_image_grid | borderless_word_cluster
    text_source: str
    provenance: str
    warnings: list[str] = field(default_factory=list)
    structure_confidence: Optional[float] = None
    supporting_evidence: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class StructureBlock:
    type: str  # heading | paragraph | list | caption
    page: int
    box: Box
    text: str
    reading_order: int = 0
    level: Optional[int] = None
    list_style: Optional[str] = None
    items: list[str] = field(default_factory=list)
    line_ids: list[str] = field(default_factory=list)
    confidence: Optional[float] = None
    method: str = "layout_heuristic"
    provenance: str = "hypothesis"
    warnings: list[str] = field(default_factory=list)
    supporting_evidence: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class PageRaster:
    """Page reference image plus geometry metadata."""

    page: int
    image_bgr: np.ndarray
    width: int
    height: int
    dpi: float
    rotation: int = 0
    width_pt: Optional[float] = None
    height_pt: Optional[float] = None

    @property
    def shape(self) -> tuple[int, int]:
        return (self.height, self.width)


@dataclass
class EffectiveConfig:
    """Resolved configuration for a single extraction job."""

    extraction_type: str = "auto"
    pages: list[int] = field(default_factory=list)
    total_pages: int = 0
    extract_text: bool = True
    extract_tables: bool = True
    extract_charts: bool = True
    extract_structure: bool = True
    extract_words: bool = True
    languages: list[str] = field(default_factory=lambda: ["eng"])
    pdf_dpi: int = 200
    preprocessing: dict[str, Any] = field(default_factory=dict)
    advanced: dict[str, Any] = field(default_factory=dict)
    auto_rotate: bool = True
    ocr_enabled: bool = True
    ocr_psm: int = 3
    ocr_timeout_seconds: float = 120.0
    borderless_tables: bool = True
    table_strategy: str = "auto"
    chart_min_pixels: int = 60


@dataclass
class JobProgress:
    """Mutable progress state shared between the pipeline and job manager."""

    progress: float = 0.0
    stage: Optional[str] = None
    message: Optional[str] = None


ProgressCallback = Callable[[float, str, Optional[str]], None]
CancelCheck = Callable[[], bool]
