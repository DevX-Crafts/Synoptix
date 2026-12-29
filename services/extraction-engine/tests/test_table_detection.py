from __future__ import annotations

import numpy as np

from synoptix_engine.schemas.result import BBox, TextLineResult, TextWordResult
from synoptix_engine.tables.detect import detect_image_tables
from synoptix_engine.tables.reconstruct import build_table_result


def make_line(index: int, y: float, left: str, right: str) -> TextLineResult:
    words = [
        TextWordResult(
            index=0,
            text=left,
            original_text=left,
            bbox=BBox(x=0.08, y=y / 300, width=0.18, height=0.05),
            bbox_pixels=BBox(x=40, y=y, width=90, height=15),
            confidence=0.97,
            source="ocr",
            method="tesseract",
        ),
        TextWordResult(
            index=1,
            text=right,
            original_text=right,
            bbox=BBox(x=0.48, y=y / 300, width=0.25, height=0.05),
            bbox_pixels=BBox(x=240, y=y, width=125, height=15),
            confidence=0.95,
            source="ocr",
            method="tesseract",
        ),
    ]
    return TextLineResult(
        id=f"line-{index}",
        element_type="text",
        type="text",
        source_document_id="fixture",
        page=1,
        bbox=BBox(x=0.08, y=y / 300, width=0.65, height=0.05),
        bbox_pixels=BBox(x=40, y=y, width=325, height=15),
        original_value=f"{left} {right}",
        normalized_value=f"{left} {right}",
        extraction_method="tesseract",
        method="tesseract",
        confidence=0.96,
        text=f"{left} {right}",
        source="ocr",
        words=words,
    )


def test_borderless_table_is_labeled_as_heuristic_and_preserves_values() -> None:
    lines = [
        make_line(0, 30, "Region", "Revenue"),
        make_line(1, 70, "EMEA", "420"),
        make_line(2, 110, "APAC", "310"),
        make_line(3, 150, "AMER", "270"),
    ]
    raw_tables = detect_image_tables(np.full((300, 500, 3), 255, dtype=np.uint8), lines, 1)

    assert len(raw_tables) == 1
    raw = raw_tables[0]
    assert raw.strategy == "borderless_word_cluster"
    assert raw.provenance == "hypothesis"
    assert raw.warnings
    result = build_table_result(
        raw,
        element_id="table-fixture",
        document_id="fixture",
        page_width=500,
        page_height=300,
    )
    assert result is not None
    assert result.column_headers == ["Region", "Revenue"]
    assert result.rows == [["EMEA", "420"], ["APAC", "310"], ["AMER", "270"]]
