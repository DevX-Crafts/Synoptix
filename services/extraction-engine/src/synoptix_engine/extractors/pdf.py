"""PDF inspection, page rendering, native text extraction and vector table detection.

Coordinates:
* PyMuPDF text and table coordinates are first transformed with
  ``page.rotation_matrix`` so they match the upright page as displayed, then
  scaled by ``dpi / 72`` to the reference pixel space.
* Pages are rendered one at a time; large documents are never fully rasterized
  in memory.
"""

from __future__ import annotations

import statistics
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from synoptix_engine.core.errors import CorruptedFileError, FileTooLargeError
from synoptix_engine.core.models import RawCell, RawTable, TextLine, Word
from synoptix_engine.utilities.geometry import Box
from synoptix_engine.utilities.text import collapse_whitespace, normalize_unicode

try:  # PyMuPDF >= 1.24 exposes both module names
    import pymupdf as fitz  # type: ignore
except Exception:  # pragma: no cover
    import fitz  # type: ignore


@dataclass
class PdfPageInfo:
    page: int
    width: int
    height: int
    width_pt: float
    height_pt: float
    rotation: int = 0


@dataclass
class PdfInspection:
    page_count: int
    pages: list[PdfPageInfo] = field(default_factory=list)
    encrypted: bool = False
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class NativeTextResult:
    lines: list[TextLine] = field(default_factory=list)
    words: list[Word] = field(default_factory=list)
    alnum_chars: int = 0
    char_count: int = 0
    block_count: int = 0
    span_count: int = 0


def open_pdf(path: Path):
    try:
        document = fitz.open(str(path))
    except Exception as exc:
        raise CorruptedFileError(f"PDF could not be opened: {exc}") from exc
    if document.needs_pass or document.is_encrypted and not document.is_pdf:
        document.close()
        raise CorruptedFileError("This PDF is password protected or encrypted and cannot be read.")
    return document


def _page_reference_dims(page, dpi: int) -> tuple[int, int, float, float]:
    rect = page.rect
    width_pt, height_pt = float(rect.width), float(rect.height)
    scale = dpi / 72.0
    return max(1, int(round(width_pt * scale))), max(1, int(round(height_pt * scale))), width_pt, height_pt


def inspect_pdf_file(path: Path, dpi: int, max_pages: int) -> PdfInspection:
    try:
        document = fitz.open(str(path))
    except Exception as exc:
        raise CorruptedFileError(f"PDF could not be opened: {exc}") from exc
    try:
        if getattr(document, "needs_pass", False):
            raise CorruptedFileError("This PDF is password protected and cannot be read.")
        page_count = int(document.page_count)
        if page_count <= 0:
            raise CorruptedFileError("The PDF contains no pages.")
        if page_count > max_pages:
            raise FileTooLargeError(
                f"The PDF has {page_count} pages, which exceeds the configured limit of {max_pages} pages."
            )
        pages: list[PdfPageInfo] = []
        warnings_list: list[str] = []
        for index in range(page_count):
            page = document[index]
            width, height, width_pt, height_pt = _page_reference_dims(page, dpi)
            pages.append(
                PdfPageInfo(
                    page=index + 1,
                    width=width,
                    height=height,
                    width_pt=round(width_pt, 2),
                    height_pt=round(height_pt, 2),
                    rotation=int(page.rotation or 0),
                )
            )
            if page.rotation:
                warnings_list.append(f"Page {index + 1} has a stored rotation of {page.rotation} degrees (applied).")
        metadata = {}
        try:
            meta = document.metadata or {}
            for key in ("title", "author", "subject", "creator", "producer"):
                if meta.get(key):
                    metadata[key] = str(meta[key])
        except Exception:
            metadata = {}
        return PdfInspection(page_count=page_count, pages=pages, warnings=warnings_list, metadata=metadata)
    except (CorruptedFileError, FileTooLargeError):
        raise
    except Exception as exc:
        raise CorruptedFileError(f"PDF structure could not be read: {exc}") from exc
    finally:
        document.close()


def render_pdf_page_bgr(page, dpi: int) -> np.ndarray:
    """Render a PDF page upright (rotation applied) as a BGR uint8 array."""
    scale = dpi / 72.0
    pixmap = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False, colorspace=fitz.csRGB)
    try:
        buffer = np.frombuffer(pixmap.samples, dtype=np.uint8)
        rgb = buffer.reshape(pixmap.height, pixmap.width, 3)
        bgr = np.ascontiguousarray(rgb[:, :, ::-1])
    finally:
        del pixmap
    return bgr


def create_pdf_preview(path: Path, output_path: Path, page_number: int = 1, dpi: int = 144) -> None:
    """Render one PDF page (1-based) to a PNG preview."""
    document = fitz.open(str(path))
    try:
        index = max(0, min(document.page_count - 1, page_number - 1))
        page = document[index]
        scale = dpi / 72.0
        pixmap = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        pixmap.save(str(output_path))
        del pixmap
    finally:
        document.close()


def _transform_rect_to_box(rect_like, rotation_matrix, scale: float, page_w: int, page_h: int) -> Box:
    rect = fitz.Rect(rect_like) * rotation_matrix
    return Box(
        x=rect.x0 * scale,
        y=rect.y0 * scale,
        width=max(0.0, (rect.x1 - rect.x0) * scale),
        height=max(0.0, (rect.y1 - rect.y0) * scale),
    ).clamp(page_w, page_h)


def extract_native_text(page, page_number: int, dpi: int, page_w: int, page_h: int) -> NativeTextResult:
    """Extract native text as lines and words with rotation-aware pixel boxes."""
    try:
        raw = page.get_text("rawdict")
    except Exception:
        return NativeTextResult()
    rotation = page.rotation_matrix
    scale = dpi / 72.0
    lines: list[TextLine] = []
    all_words: list[Word] = []
    alnum_count = 0
    total_chars = 0
    block_counter = 0
    word_order = 0
    span_count = 0

    for block in raw.get("blocks", []):
        if block.get("type") != 0:
            continue
        block_counter += 1
        line_in_block = 0
        for line in block.get("lines", []):
            line_in_block += 1
            line_chars: list[str] = []
            word_chars: list[list[tuple[str, tuple[float, float, float, float], bool, float]]] = []
            current: list[tuple[str, tuple[float, float, float, float], bool, float]] = []
            prev_raw_x1: float | None = None
            current_size_pt: float = 0.0

            def flush_word(
                bound_word_chars: list[list[tuple[str, tuple[float, float, float, float], bool, float]]] = word_chars,
            ) -> None:
                nonlocal current
                if current:
                    bound_word_chars.append(current)
                    current = []

            for span in line.get("spans", []):
                span_count += 1
                size_pt = float(span.get("size", 0.0) or 0.0)
                flags = int(span.get("flags", 0) or 0)
                font_name = str(span.get("font", "") or "").lower()
                bold = bool(flags & 16) or any(tag in font_name for tag in ("bold", "black", "heavy", "semibold"))
                for char in span.get("chars", []):
                    ch = str(char.get("c", ""))
                    bbox = char.get("bbox")
                    if not ch or not bbox:
                        continue
                    line_chars.append(ch)
                    raw_x0, raw_y0, raw_x1, raw_y1 = (float(v) for v in bbox[:4])
                    if ch.isspace():
                        flush_word()
                        prev_raw_x1 = raw_x1
                        continue
                    if prev_raw_x1 is not None and current:
                        gap = raw_x0 - prev_raw_x1
                        if gap > max(0.5, 0.45 * current_size_pt or 0.45 * size_pt):
                            flush_word()
                    if not current:
                        current_size_pt = size_pt
                    current.append((ch, (raw_x0, raw_y0, raw_x1, raw_y1), bold, size_pt))
                    prev_raw_x1 = raw_x1
            flush_word()

            line_text = collapse_whitespace(normalize_unicode("".join(line_chars)))
            words: list[Word] = []
            word_index = 0
            for chars in word_chars:
                text = normalize_unicode("".join(item[0] for item in chars)).strip()
                if not text:
                    continue
                boxes = [
                    _transform_rect_to_box(item[1], rotation, scale, page_w, page_h)
                    for item in chars
                ]
                word_box = Box.union_all(boxes)
                if word_box.width <= 0 or word_box.height <= 0:
                    continue
                bold_flags = [item[2] for item in chars]
                sizes = [item[3] * scale for item in chars if item[3] > 0]
                word_index += 1
                word_order += 1
                word = Word(
                    text=text,
                    box=word_box,
                    confidence=None,
                    source="native",
                    method="pymupdf_native",
                    block=block_counter,
                    paragraph=block_counter,
                    line=line_in_block,
                    order=word_order,
                    font_size=round(statistics.median(sizes), 2) if sizes else None,
                    is_bold=(sum(1 for flag in bold_flags if flag) / len(bold_flags)) >= 0.5,
                    bold_fraction=round(sum(1 for flag in bold_flags if flag) / len(bold_flags), 3),
                )
                words.append(word)
                all_words.append(word)
            if not words:
                continue
            if not line_text:
                line_text = collapse_whitespace("".join(w.text for w in words))
            total_chars += len(line_text)
            alnum_count += sum(1 for ch in line_text if ch.isalnum())
            sizes_line = [w.font_size for w in words if w.font_size]
            bold_flags_line = [w.is_bold for w in words if w.is_bold is not None]
            lines.append(
                TextLine(
                    page=page_number,
                    text=line_text,
                    box=Box.union_all(w.box for w in words),
                    words=words,
                    confidence=None,
                    source="native",
                    method="pymupdf_native",
                    block=word.block,
                    paragraph=word.paragraph,
                    line=word.line,
                    order=min(w.order for w in words),
                    font_size=round(statistics.median(sizes_line), 2) if sizes_line else None,
                    is_bold=(sum(1 for flag in bold_flags_line if flag) / len(bold_flags_line) >= 0.5)
                    if bold_flags_line
                    else None,
                )
            )

    return NativeTextResult(
        lines=lines,
        words=all_words,
        alnum_chars=alnum_count,
        char_count=total_chars,
        block_count=block_counter,
        span_count=span_count,
    )


def assign_words_to_cells(cells: list[RawCell], words: list[Word]) -> None:
    """Attach OCR confidence, bold fraction and font size from words inside each cell."""
    for cell in cells:
        if cell.box is None:
            continue
        inside = [w for w in words if cell.box.contains_point(w.box.center_x, w.box.center_y)]
        if not inside:
            continue
        confidences = [w.confidence for w in inside if w.confidence is not None]
        if confidences:
            cell.confidence = round(sum(confidences) / len(confidences), 4)
        bold_values = [w.bold_fraction if w.bold_fraction is not None else (1.0 if w.is_bold else 0.0)
                       for w in inside if w.is_bold is not None or w.bold_fraction is not None]
        if bold_values:
            cell.style_bold = round(sum(bold_values) / len(bold_values), 3)
        sizes = [w.font_size for w in inside if w.font_size]
        if sizes:
            cell.font_size = round(statistics.median(sizes), 2)


def build_raw_table_from_cells(
    *,
    page_number: int,
    row_cells: list[list[Any]],
    data: list[list[Any]],
    transform_box: Callable[[Any], Box],
    method: str,
    strategy: str,
    text_source: str,
    provenance: str,
    warnings: list[str] | None = None,
    words: list[Word] | None = None,
    structure_confidence: float | None = None,
    supporting_evidence: list[dict[str, Any]] | None = None,
) -> RawTable | None:
    """Build a RawTable from PyMuPDF/pdfplumber style row-cell matrices.

    ``row_cells[r][c]`` is a bbox for the anchor cell at grid position (r, c) or
    ``None`` when the slot is covered by a merged cell. ``data[r][c]`` holds the
    extracted cell text for anchors.
    """
    num_rows = len(row_cells)
    num_cols = max((len(row) for row in row_cells), default=0)
    if num_rows == 0 or num_cols == 0:
        return None
    cells: list[RawCell] = []
    seen: dict[tuple[float, ...], RawCell] = {}
    union_box: Box | None = None
    for r in range(num_rows):
        row = row_cells[r]
        for c in range(len(row)):
            bbox = row[c]
            if bbox is None:
                continue
            key = tuple(round(float(v), 1) for v in bbox[:4])
            if key in seen:
                existing = seen[key]
                existing.row_span = max(existing.row_span, r - existing.row + 1)
                existing.col_span = max(existing.col_span, c - existing.col + 1)
                continue
            col_span = 1
            while c + col_span < len(row) and row[c + col_span] is None:
                # Only treat following Nones as covered by this cell when the data
                # matrix has no independent value there.
                if r < len(data) and c + col_span < len(data[r]) and data[r][c + col_span] not in (None, ""):
                    break
                col_span += 1
            raw_text = ""
            if r < len(data) and c < len(data[r]) and data[r][c] is not None:
                raw_text = str(data[r][c])
            try:
                box = transform_box(bbox)
            except Exception:
                continue
            if box.width <= 1 or box.height <= 1:
                continue
            cell = RawCell(
                row=r,
                col=c,
                row_span=1,
                col_span=col_span,
                original_text=raw_text.strip(),
                normalized_text=collapse_whitespace(raw_text),
                box=box,
                confidence=None,
                text_source=text_source,
            )
            seen[key] = cell
            cells.append(cell)
            union_box = box if union_box is None else union_box.union(box)
    if not cells or union_box is None:
        return None
    if words:
        assign_words_to_cells(cells, words)
    return RawTable(
        page=page_number,
        box=union_box,
        cells=cells,
        num_rows=num_rows,
        num_cols=num_cols,
        method=method,
        strategy=strategy,
        text_source=text_source,
        provenance=provenance,
        warnings=list(warnings or []),
        structure_confidence=structure_confidence,
        supporting_evidence=list(supporting_evidence or []),
    )


def extract_native_tables(
    page,
    page_number: int,
    dpi: int,
    page_w: int,
    page_h: int,
    words: list[Word],
) -> list[RawTable]:
    """Detect ruled tables from PDF vector lines using PyMuPDF's table finder."""
    try:
        finder = page.find_tables(strategy="lines")
    except Exception:
        return []
    tables = getattr(finder, "tables", None) or []
    rotation = page.rotation_matrix
    scale = dpi / 72.0

    def transform(bbox) -> Box:
        return _transform_rect_to_box(bbox, rotation, scale, page_w, page_h)

    results: list[RawTable] = []
    for table in tables:
        try:
            rows = table.rows
            row_cells = [list(row.cells) for row in rows]
            data = table.extract() or []
        except Exception:
            continue
        if len(row_cells) < 2:
            continue
        raw = build_raw_table_from_cells(
            page_number=page_number,
            row_cells=row_cells,
            data=data,
            transform_box=transform,
            method="pymupdf_table_lines",
            strategy="ruled_pdf_vectors",
            text_source="native",
            provenance="extracted",
            words=words,
            supporting_evidence=[
                {"type": "detector", "name": "pymupdf.find_tables", "strategy": "lines", "vector_lines": True}
            ],
        )
        if raw is not None:
            results.append(raw)
    return results


def extract_pdfplumber_tables(
    path: Path,
    page_index: int,
    page_number: int,
    dpi: int,
    page_w: int,
    page_h: int,
    words: list[Word],
) -> list[RawTable]:
    """Secondary vector table detector (pdfplumber, lines strategy).

    Only used for unrotated pages when PyMuPDF's vector detector found nothing.
    pdfplumber is imported lazily so pages without tables pay no import cost.
    """
    try:
        import pdfplumber
    except Exception:
        return []
    scale = dpi / 72.0
    results: list[RawTable] = []

    def transform(bbox) -> Box:
        x0, top, x1, bottom = (float(v) for v in bbox[:4])
        return Box(x0 * scale, top * scale, max(0.0, (x1 - x0) * scale), max(0.0, (bottom - top) * scale)).clamp(
            page_w, page_h
        )

    try:
        with pdfplumber.open(str(path)) as pdf:
            if page_index >= len(pdf.pages):
                return []
            pdf_page = pdf.pages[page_index]
            if getattr(pdf_page, "rotation", 0):
                return []
            found = pdf_page.find_tables({"vertical_strategy": "lines", "horizontal_strategy": "lines"})
            for table in found:
                try:
                    row_cells = [list(row.cells) for row in table.rows]
                    data = table.extract() or []
                except Exception:
                    continue
                if len(row_cells) < 2:
                    continue
                raw = build_raw_table_from_cells(
                    page_number=page_number,
                    row_cells=row_cells,
                    data=data,
                    transform_box=transform,
                    method="pdfplumber_table_lines",
                    strategy="ruled_pdf_vectors",
                    text_source="native",
                    provenance="extracted",
                    words=words,
                    supporting_evidence=[
                        {"type": "detector", "name": "pdfplumber.find_tables", "strategy": "lines", "fallback": True}
                    ],
                )
                if raw is not None:
                    results.append(raw)
    except Exception:
        return results
    return results
