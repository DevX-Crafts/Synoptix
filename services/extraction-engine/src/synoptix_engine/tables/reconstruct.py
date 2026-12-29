"""Table grid reconstruction, merged-cell handling, header detection and typing.

The detector modules produce :class:`RawTable` objects (positions and text in
reference pixels). This module turns them into wire-level ``TableResult``
objects with:

* full grid expansion (covered merged slots become empty strings),
* leading/trailing empty row/column trimming,
* cell text normalization and strict numeric typing,
* body/header separation with explicit heuristic signals,
* flattened multi-row column headers (``"Group / Sub"``),
* per-cell bounding boxes and confidences.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import Any, Optional

from synoptix_engine.core.models import RawCell, RawTable
from synoptix_engine.schemas.result import BBox, TableCellResult, TableResult
from synoptix_engine.utilities.geometry import Box
from synoptix_engine.utilities.numbers import parse_number_details
from synoptix_engine.utilities.text import collapse_whitespace


@dataclass
class TableGrid:
    """Expanded grid view over a RawTable."""

    raw: RawTable
    num_rows: int
    num_cols: int
    anchors: dict[tuple[int, int], RawCell]
    anchor_by_slot: dict[tuple[int, int], RawCell]

    @classmethod
    def from_raw(cls, raw: RawTable) -> "TableGrid":
        num_rows = max(1, int(raw.num_rows))
        num_cols = max(1, int(raw.num_cols))
        anchors: dict[tuple[int, int], RawCell] = {}
        for cell in raw.cells:
            r = max(0, min(num_rows - 1, int(cell.row)))
            c = max(0, min(num_cols - 1, int(cell.col)))
            r_span = max(1, min(int(cell.row_span or 1), num_rows - r))
            c_span = max(1, min(int(cell.col_span or 1), num_cols - c))
            cell.row, cell.col = r, c
            cell.row_span, cell.col_span = r_span, c_span
            if (r, c) not in anchors:
                anchors[(r, c)] = cell
        anchor_by_slot: dict[tuple[int, int], RawCell] = {}
        for (r, c), cell in anchors.items():
            for rr in range(r, min(num_rows, r + cell.row_span)):
                for cc in range(c, min(num_cols, c + cell.col_span)):
                    anchor_by_slot.setdefault((rr, cc), cell)
        # Ensure empty cells exist for every grid slot.
        for r in range(num_rows):
            for c in range(num_cols):
                if (r, c) not in anchors:
                    anchors[(r, c)] = RawCell(row=r, col=c, original_text="", normalized_text="")
        return cls(raw=raw, num_rows=num_rows, num_cols=num_cols, anchors=anchors, anchor_by_slot=anchor_by_slot)

    def anchor(self, r: int, c: int) -> RawCell:
        return self.anchors.get((r, c)) or self.anchor_by_slot.get((r, c)) or RawCell(row=r, col=c)

    def value_at(self, r: int, c: int) -> str:
        cell = self.anchor_by_slot.get((r, c))
        if cell is None:
            return ""
        return collapse_whitespace(cell.original_text) if cell.original_text else collapse_whitespace(cell.normalized_text)

    def exact_value(self, r: int, c: int) -> str:
        """Value only if (r, c) is the anchor slot of its cell (used for body rows)."""
        cell = self.anchors.get((r, c))
        if cell is None:
            return ""
        return collapse_whitespace(cell.original_text) if cell.original_text else collapse_whitespace(cell.normalized_text)

    def exact_original(self, r: int, c: int) -> str:
        cell = self.anchors.get((r, c))
        if cell is None:
            return ""
        return (cell.original_text or cell.normalized_text or "").strip()

    def row_values(self, r: int) -> list[str]:
        return [self.value_at(r, c) for c in range(self.num_cols)]

    def row_anchor_count(self, r: int) -> int:
        return sum(1 for c in range(self.num_cols) if (r, c) in self.anchors and self.value_at(r, c) != "")


def trim_table_edges(raw: RawTable) -> Optional[RawTable]:
    """Remove fully-empty leading/trailing rows and columns; return None if empty."""
    grid = TableGrid.from_raw(raw)
    rows, cols = grid.num_rows, grid.num_cols

    def row_has_text(r: int) -> bool:
        return any(bool(grid.value_at(r, c)) for c in range(cols))

    def col_has_text(c: int) -> bool:
        return any(bool(grid.value_at(r, c)) for r in range(rows))

    top = 0
    while top < rows and not row_has_text(top):
        top += 1
    bottom = rows - 1
    while bottom >= top and not row_has_text(bottom):
        bottom -= 1
    left = 0
    while left < cols and not col_has_text(left):
        left += 1
    right = cols - 1
    while right >= left and not col_has_text(right):
        right -= 1
    if top > bottom or left > right:
        return None
    new_rows = bottom - top + 1
    new_cols = right - left + 1
    new_cells: list[RawCell] = []
    for cell in raw.cells:
        # Keep anchors that start inside the trimmed window.
        if cell.row < top or cell.col < left or cell.row > bottom or cell.col > right:
            continue
        row = cell.row - top
        col = cell.col - left
        row_span = min(cell.row_span, new_rows - row)
        col_span = min(cell.col_span, new_cols - col)
        new_cells.append(
            RawCell(
                row=row,
                col=col,
                row_span=row_span,
                col_span=col_span,
                original_text=cell.original_text,
                normalized_text=cell.normalized_text,
                box=cell.box,
                confidence=cell.confidence,
                text_source=cell.text_source,
                word_ids=list(cell.word_ids),
                style_bold=cell.style_bold,
                font_size=cell.font_size,
            )
        )
    trimmed = RawTable(
        page=raw.page,
        box=raw.box,
        cells=new_cells,
        num_rows=new_rows,
        num_cols=new_cols,
        method=raw.method,
        strategy=raw.strategy,
        text_source=raw.text_source,
        provenance=raw.provenance,
        warnings=list(raw.warnings),
        structure_confidence=raw.structure_confidence,
        supporting_evidence=list(raw.supporting_evidence),
    )
    return trimmed


def _is_numeric(text: str) -> bool:
    if not text:
        return False
    return parse_number_details(text) is not None


def _style_is_header(grid: TableGrid, row: int) -> tuple[bool, list[str]]:
    signals: list[str] = []
    bold_values: list[float] = []
    sizes: list[float] = []
    for c in range(grid.num_cols):
        cell = grid.anchors.get((row, c))
        if cell is None:
            continue
        if cell.style_bold is not None:
            bold_values.append(cell.style_bold)
        if cell.font_size:
            sizes.append(cell.font_size)
    if bold_values:
        mean_bold = sum(bold_values) / len(bold_values)
        if mean_bold >= 0.6:
            signals.append(f"bold_style({mean_bold:.2f})")
    return (len(signals) > 0), signals


def _font_larger_than_body(grid: TableGrid, row: int) -> tuple[bool, list[str]]:
    sizes_row: list[float] = []
    sizes_body: list[float] = []
    for c in range(grid.num_cols):
        cell = grid.anchors.get((row, c))
        if cell is not None and cell.font_size:
            sizes_row.append(cell.font_size)
    for r in range(row + 1, grid.num_rows):
        for c in range(grid.num_cols):
            cell = grid.anchors.get((r, c))
            if cell is not None and cell.font_size and grid.value_at(r, c):
                sizes_body.append(cell.font_size)
    if len(sizes_row) >= 1 and len(sizes_body) >= 1:
        if statistics.median(sizes_row) >= statistics.median(sizes_body) * 1.08:
            return True, ["larger_font_size"]
    return False, []


def _detect_header_rows(grid: TableGrid) -> tuple[int, list[str], list[str]]:
    """Heuristic header detection.

    Returns ``(header_row_count, signals, warnings)``. The rules are explicit so
    callers can inspect why a header was or was not claimed.
    """
    rows, cols = grid.num_rows, grid.num_cols
    warnings: list[str] = []
    if rows < 2:
        return 0, [], warnings

    def non_empty_ratio(r: int) -> float:
        if cols <= 0:
            return 0.0
        non_empty = 0
        for c in range(cols):
            cell = grid.anchors.get((r, c))
            if cell is not None and grid.value_at(r, c):
                non_empty += 1
        return non_empty / cols

    def header_like_row(r: int) -> bool:
        values = [grid.value_at(r, c) for c in range(cols)]
        filled = [v for v in values if v]
        if not filled:
            return False
        numeric = sum(1 for v in filled if _is_numeric(v))
        return numeric == 0 or numeric / len(filled) <= 0.2

    # Rule 1: explicit style signals (native PDF fonts captured from words).
    style_ok, style_signals = _style_is_header(grid, 0)
    larger_ok, larger_signals = _font_larger_than_body(grid, 0)

    # Rule 2: merged group headers in the first row followed by a label row.
    has_col_span_row0 = any(
        cell.row == 0 and cell.col_span > 1 and bool(grid.value_at(0, cell.col)) for cell in grid.anchors.values()
    )
    # A second-row candidate exists when row 1 is fully populated with labels while
    # row 0 contains horizontal spans (grouped headers).
    if has_col_span_row0 and rows >= 3 and non_empty_ratio(1) >= 0.6 and header_like_row(1):
        # Multi-row header: check type contrast between header row(s) and body.
        body_start = 2
        contrast_cols = 0
        for c in range(cols):
            top_val = grid.value_at(0, c)
            if _is_numeric(top_val):
                continue
            body_vals = [grid.value_at(r, c) for r in range(body_start, rows)]
            filled = [v for v in body_vals if v]
            if filled:
                numeric = sum(1 for v in filled if _is_numeric(v))
                if numeric / len(filled) >= 0.5:
                    contrast_cols += 1
        style_row1, style_signals_1 = _style_is_header(grid, 1)
        if contrast_cols >= 1 or style_ok or style_row1 or header_like_row(body_start):
            signals = ["merged_group_header_row", "second_header_row"]
            if contrast_cols >= 1:
                signals.append(f"numeric_contrast_columns({contrast_cols})")
            signals.extend(style_signals + style_signals_1)
            return 2, signals, warnings

    # Rule 3: type contrast — header row is text, body column is numeric.
    first_values = [grid.value_at(0, c) for c in range(cols)]
    first_filled = [v for v in first_values if v]
    if first_filled and header_like_row(0) and len(first_filled) / max(cols, 1) >= 0.6:
        contrast_cols = 0
        for c in range(cols):
            header_val = grid.value_at(0, c)
            if not header_val or _is_numeric(header_val):
                continue
            body_vals = [grid.value_at(r, c) for r in range(1, rows)]
            filled = [v for v in body_vals if v]
            if filled:
                numeric = sum(1 for v in filled if _is_numeric(v))
                if numeric / len(filled) >= 0.5:
                    contrast_cols += 1
        if contrast_cols >= 1:
            signals = [f"numeric_contrast_columns({contrast_cols})"]
            signals.extend(style_signals + larger_signals)
            return 1, signals, warnings

    # Rule 4: native typography (bold or larger font) on the first row.
    if (style_ok or larger_ok) and header_like_row(0) and non_empty_ratio(0) >= 0.5:
        return 1, style_signals + larger_signals, warnings

    # Rule 5: text-only table heuristic. Weak by nature; requires several cues.
    first_all_text = bool(first_filled) and all(not _is_numeric(v) for v in first_filled)
    if first_all_text and len(first_filled) == cols and rows >= 3:
        short_labels = all(len(v.split()) <= 3 for v in first_filled)
        title_like = sum(1 for v in first_filled if v[:1].isupper() or v.isupper()) / len(first_filled)
        # Do body columns contain values that differ in length / type from the header?
        changed_columns = 0
        for c in range(cols):
            header_val = first_values[c]
            body_vals = [grid.value_at(r, c) for r in range(1, rows)]
            filled = [v for v in body_vals if v]
            if not filled:
                continue
            if any(v != header_val for v in filled) and (
                any(_is_numeric(v) for v in filled)
                or statistics.median(len(v) for v in filled) > len(header_val) * 1.3
                or any(v.islower() for v in filled)
            ):
                changed_columns += 1
        if short_labels and title_like >= 0.6 and changed_columns >= max(1, cols - 1):
            header_like_body = any(not _is_numeric(v) for r in range(1, rows) for v in [grid.value_at(r, c) for c in range(cols)] if v)
            if header_like_body:
                warnings.append(
                    "Header row inferred from text-only layout heuristics; verify before relying on column names."
                )
                return 1, ["text_only_layout_heuristic"], warnings
    return 0, [], warnings


def _cell_bbox(cell: RawCell, page_w: int, page_h: int) -> tuple[Optional[BBox], Optional[BBox]]:
    if cell.box is None:
        return None, None
    return (
        BBox(**cell.box.normalize(page_w, page_h)),
        BBox(**cell.box.to_dict(2)),
    )


def build_table_result(
    raw: RawTable,
    *,
    element_id: str,
    document_id: str,
    page_width: int,
    page_height: int,
    reading_order: int = 0,
    method_name: Optional[str] = None,
) -> Optional[TableResult]:
    """Build the public TableResult from a RawTable. Returns None when empty."""
    trimmed = trim_table_edges(raw)
    if trimmed is None:
        return None
    grid = TableGrid.from_raw(trimmed)
    rows, cols = grid.num_rows, grid.num_cols
    if rows < 1 or cols < 1:
        return None
    # A single cell is not a table.
    if rows < 2 and cols < 2:
        return None

    header_rows, header_signals, header_warnings = _detect_header_rows(grid)
    header_rows = max(0, min(header_rows, rows - 1 if rows > 1 else 0))
    if header_rows == 0 and rows >= 2:
        # Keep a diagnostic when no header was claimed, unless the table clearly has none.
        first_vals = [grid.value_at(0, c) for c in range(cols)]
        if any(_is_numeric(v) for v in first_vals if v):
            header_warnings.append("No header row detected: the first row contains numeric data.")

    full_rows = [[grid.value_at(r, c) for c in range(cols)] for r in range(rows)]
    full_original_rows = [[grid.exact_original(r, c) if (r, c) in grid.anchors else "" for c in range(cols)] for r in range(rows)]
    # For covered slots, leave original body cell empty (handled below through exact anchors).

    # Flattened column headers across header rows.
    column_headers: list[str] = []
    if header_rows > 0:
        for c in range(cols):
            parts: list[str] = []
            for r in range(header_rows):
                value = grid.value_at(r, c)
                if value and (not parts or parts[-1] != value):
                    parts.append(value)
            column_headers.append(" / ".join(parts))
    header_cells = full_rows[:header_rows]

    body_start = header_rows
    body_rows: list[list[str]] = []
    body_original_rows: list[list[str]] = []
    body_cells: list[TableCellResult] = []

    for r in range(body_start, rows):
        logical_row = r - body_start
        value_row: list[str] = []
        original_row: list[str] = []
        for c in range(cols):
            anchor = grid.anchors.get((r, c))
            if anchor is None:
                # Covered by a merged cell anchored above/left; leave empty in the matrix.
                value_row.append("")
                original_row.append("")
                continue
            original_text = (anchor.original_text or anchor.normalized_text or "").strip()
            normalized = collapse_whitespace(original_text)
            parsed = parse_number_details(normalized) if normalized else None
            numeric_value = parsed.value if parsed is not None else None
            if not normalized:
                data_type = "empty"
            elif parsed is not None:
                data_type = "percent" if parsed.kind == "percent" else "currency" if parsed.kind == "currency" else "number"
            else:
                data_type = "text"
            value_row.append(normalized)
            original_row.append(original_text)
            norm_bbox, px_bbox = _cell_bbox(anchor, page_width, page_height)
            body_cells.append(
                TableCellResult(
                    row=logical_row,
                    col=c,
                    row_span=max(1, min(anchor.row_span, rows - r)),
                    col_span=max(1, min(anchor.col_span, cols - c)),
                    value=normalized,
                    original_value=original_text,
                    normalized_value=normalized,
                    numeric_value=round(numeric_value, 6) if numeric_value is not None and abs(numeric_value) < 1e15 else numeric_value,
                    data_type=data_type,
                    is_header=False,
                    bbox=norm_bbox,
                    bbox_pixels=px_bbox,
                    confidence=round(anchor.confidence, 4) if anchor.confidence is not None else None,
                    provenance="extracted",
                    method=method_name or trimmed.method,
                )
            )
        body_rows.append(value_row)
        body_original_rows.append(original_row)

    # Row headers: leading column with textual identifiers.
    row_headers: list[str] = []
    if header_rows > 0 and cols >= 2 and body_rows:
        first_col = [grid.value_at(r, 0) for r in range(body_start, rows)]
        non_empty = [v for v in first_col if v]
        if non_empty:
            non_numeric = sum(1 for v in non_empty if not _is_numeric(v))
            other_numeric = 0
            other_filled = 0
            for r in range(body_start, rows):
                for c in range(1, cols):
                    v = grid.value_at(r, c)
                    if v:
                        other_filled += 1
                        if _is_numeric(v):
                            other_numeric += 1
            if non_numeric / len(non_empty) >= 0.7 and (
                other_filled == 0 or other_numeric / max(1, other_filled) >= 0.3
            ):
                row_headers = [v for v in first_col]

    # Table-level confidence: mean of cell OCR word confidences when available,
    # otherwise null (native PDF cells carry no meaningful confidence score).
    confidence_values = [cell.confidence for cell in trimmed.cells if cell.confidence is not None]
    table_confidence: Optional[float] = None
    if confidence_values:
        table_confidence = round(sum(confidence_values) / len(confidence_values), 4)

    norm_bbox = raw.box.normalize(page_width, page_height)
    px_bbox = raw.box.to_dict(2)
    method = method_name or raw.method

    header_desc = {
        "type": "header_detection",
        "algorithm": "layout_heuristic",
        "header_rows": header_rows,
        "signals": header_signals,
        "warnings": header_warnings,
    }
    supporting = list(trimmed.supporting_evidence) + [header_desc]
    if trimmed.structure_confidence is not None:
        supporting.append({"type": "structure_regularity", "score": trimmed.structure_confidence})

    warnings = list(trimmed.warnings) + list(header_warnings)
    original_full_tsv = "\n".join("\t".join(row) for row in full_original_rows)
    normalized_matrix: list[list[str]] = []
    if header_rows > 0:
        normalized_matrix.append(column_headers)
    normalized_matrix.extend(body_rows)
    normalized_tsv = "\n".join("\t".join(row) for row in normalized_matrix)

    return TableResult(
        id=element_id,
        element_type="table",
        type="table",
        source_document_id=document_id,
        page=raw.page,
        bbox=BBox(**norm_bbox),
        bbox_pixels=BBox(**px_bbox),
        original_value=original_full_tsv,
        normalized_value=normalized_tsv,
        extraction_method=method,
        method=method,
        confidence=table_confidence,
        provenance=raw.provenance,
        warnings=warnings,
        supporting_evidence=supporting,
        reading_order=reading_order,
        rows=body_rows,
        original_rows=body_original_rows,
        column_headers=column_headers,
        col_headers=list(column_headers),
        row_headers=row_headers,
        header_rows=header_rows,
        header_cells=header_cells,
        cells=body_cells,
        row_count=len(body_rows),
        column_count=cols,
        structure_confidence=trimmed.structure_confidence,
        strategy=trimmed.strategy,
        text_source=trimmed.text_source,
    )
