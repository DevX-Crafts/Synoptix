"""Evidence-backed image table detection from visible rules or aligned OCR text."""

from __future__ import annotations

import statistics
from typing import Any

import cv2
import numpy as np

from synoptix_engine.core.models import RawCell, RawTable
from synoptix_engine.schemas.result import TextLineResult
from synoptix_engine.utilities.geometry import Box


def _cluster(values: list[int], tolerance: int = 4) -> list[int]:
    if not values:
        return []
    groups: list[list[int]] = [[values[0]]]
    for value in values[1:]:
        if value - groups[-1][-1] <= tolerance:
            groups[-1].append(value)
        else:
            groups.append([value])
    return [int(round(sum(group) / len(group))) for group in groups]


def _line_words(lines: list[TextLineResult]) -> list[dict[str, Any]]:
    words: list[dict[str, Any]] = []
    for line in lines:
        for word in line.words:
            box = Box(**word.bbox_pixels.model_dump())
            if box.width <= 0 or box.height <= 0:
                continue
            words.append(
                {
                    "text": word.text,
                    "box": box,
                    "confidence": word.confidence,
                    "id": f"{line.id}:{word.index}",
                }
            )
    return words


def _words_in_box(words: list[dict[str, Any]], box: Box) -> list[dict[str, Any]]:
    return sorted(
        [word for word in words if box.contains_point(word["box"].center_x, word["box"].center_y)],
        key=lambda word: word["box"].x,
    )


def _ruled_tables(image: np.ndarray, words: list[dict[str, Any]], page: int) -> list[RawTable]:
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    binary = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 31, 10
    )
    height, width = gray.shape[:2]
    horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (max(15, width // 35), 1))
    vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(15, height // 35)))
    horizontal = cv2.morphologyEx(binary, cv2.MORPH_OPEN, horizontal_kernel)
    vertical = cv2.morphologyEx(binary, cv2.MORPH_OPEN, vertical_kernel)
    rules = cv2.bitwise_or(horizontal, vertical)
    contours, _ = cv2.findContours(rules, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    tables: list[RawTable] = []
    page_area = float(width * height)
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if w < max(80, width * 0.12) or h < max(40, height * 0.04) or w * h < page_area * 0.002:
            continue
        roi_h = horizontal[y : y + h, x : x + w]
        roi_v = vertical[y : y + h, x : x + w]
        row_positions = np.where((roi_h > 0).sum(axis=1) >= max(10, int(w * 0.45)))[0].tolist()
        col_positions = np.where((roi_v > 0).sum(axis=0) >= max(10, int(h * 0.45)))[0].tolist()
        ys = _cluster([y + value for value in row_positions], tolerance=max(3, h // 250))
        xs = _cluster([x + value for value in col_positions], tolerance=max(3, w // 250))
        if len(ys) < 3 or len(xs) < 3:
            continue
        cells: list[RawCell] = []
        for row, (y1, y2) in enumerate(zip(ys, ys[1:], strict=False)):
            for col, (x1, x2) in enumerate(zip(xs, xs[1:], strict=False)):
                cell_box = Box.from_xyxy(x1, y1, x2, y2)
                content = _words_in_box(words, cell_box)
                confidences = [word["confidence"] for word in content if word["confidence"] is not None]
                cells.append(
                    RawCell(
                        row=row,
                        col=col,
                        original_text=" ".join(word["text"] for word in content),
                        normalized_text=" ".join(word["text"] for word in content),
                        box=cell_box,
                        confidence=round(sum(confidences) / len(confidences), 4) if confidences else None,
                        text_source="ocr",
                        word_ids=[word["id"] for word in content],
                    )
                )
        if not cells:
            continue
        tables.append(
            RawTable(
                page=page,
                box=Box.from_xyxy(xs[0], ys[0], xs[-1], ys[-1]),
                cells=cells,
                num_rows=len(ys) - 1,
                num_cols=len(xs) - 1,
                method="opencv_ruled_grid_ocr",
                strategy="ruled_image_grid",
                text_source="ocr",
                structure_confidence=round(min(1.0, (len(xs) + len(ys)) / 12), 3),
                supporting_evidence=[
                    {
                        "type": "detector",
                        "name": "opencv_morphology",
                        "horizontal_rules": len(ys),
                        "vertical_rules": len(xs),
                    }
                ],
            )
        )
    return tables


def _borderless_table(words: list[dict[str, Any]], page: int, page_width: int) -> list[RawTable]:
    if len(words) < 6:
        return []
    heights = [word["box"].height for word in words]
    row_tolerance = max(3.0, statistics.median(heights) * 0.55)
    ordered = sorted(words, key=lambda word: (word["box"].center_y, word["box"].x))
    text_rows: list[list[dict[str, Any]]] = []
    for word in ordered:
        target = next(
            (
                row
                for row in reversed(text_rows)
                if abs(statistics.mean(item["box"].center_y for item in row) - word["box"].center_y)
                <= row_tolerance
            ),
            None,
        )
        if target is None:
            text_rows.append([word])
        else:
            target.append(word)

    row_cells: list[list[dict[str, Any]]] = []
    gap_threshold = max(18.0, statistics.median(heights) * 1.8)
    for row in text_rows:
        cells: list[list[dict[str, Any]]] = []
        for word in sorted(row, key=lambda item: item["box"].x):
            if cells and word["box"].x - cells[-1][-1]["box"].x2 <= gap_threshold:
                cells[-1].append(word)
            else:
                cells.append([word])
        if len(cells) >= 2:
            row_cells.append(
                [
                    {
                        "text": " ".join(word["text"] for word in group),
                        "box": Box.union_all(word["box"] for word in group),
                        "words": group,
                    }
                    for group in cells
                ]
            )
    if len(row_cells) < 3:
        return []

    starts = sorted(cell["box"].x for row in row_cells for cell in row)
    cluster_tolerance = max(14.0, page_width * 0.025)
    centers: list[float] = []
    members: list[list[float]] = []
    for value in starts:
        if centers and abs(value - centers[-1]) <= cluster_tolerance:
            members[-1].append(value)
            centers[-1] = statistics.mean(members[-1])
        else:
            centers.append(value)
            members.append([value])
    if len(centers) < 2 or len(centers) > 12:
        return []

    assigned_rows: list[list[dict[str, Any] | None]] = []
    stable_rows = 0
    for row in row_cells:
        slots: list[dict[str, Any] | None] = [None] * len(centers)
        for cell in row:
            col = min(range(len(centers)), key=lambda index: abs(centers[index] - cell["box"].x))
            if abs(centers[col] - cell["box"].x) > cluster_tolerance:
                continue
            if slots[col] is None:
                slots[col] = cell
        if sum(slot is not None for slot in slots) >= max(2, int(len(centers) * 0.6)):
            stable_rows += 1
            assigned_rows.append(slots)
    if stable_rows < 3:
        return []

    row_count = len(assigned_rows)
    cells: list[RawCell] = []
    boxes: list[Box] = []
    for row_index, row in enumerate(assigned_rows):
        for col_index, content in enumerate(row):
            if content is None:
                continue
            boxes.append(content["box"])
            content_words = content["words"]
            confidence_values = [word["confidence"] for word in content_words if word["confidence"] is not None]
            cells.append(
                RawCell(
                    row=row_index,
                    col=col_index,
                    original_text=content["text"],
                    normalized_text=content["text"],
                    box=content["box"],
                    confidence=(
                        round(sum(confidence_values) / len(confidence_values), 4)
                        if confidence_values
                        else None
                    ),
                    text_source="ocr",
                    word_ids=[word["id"] for word in content_words],
                )
            )
    if not boxes:
        return []
    completeness = stable_rows / max(1, len(row_cells))
    return [
        RawTable(
            page=page,
            box=Box.union_all(boxes),
            cells=cells,
            num_rows=row_count,
            num_cols=len(centers),
            method="aligned_text_ocr_heuristic",
            strategy="borderless_word_cluster",
            text_source="ocr",
            provenance="hypothesis",
            warnings=["Borderless table structure inferred from aligned OCR text; verify the row and column grouping."],
            structure_confidence=round(min(1.0, completeness * (stable_rows / (stable_rows + 2))), 3),
            supporting_evidence=[
                {
                    "type": "detector",
                    "name": "aligned_ocr_word_clusters",
                    "consistent_rows": stable_rows,
                    "candidate_rows": len(row_cells),
                    "column_start_clusters": len(centers),
                }
            ],
        )
    ]


def detect_image_tables(image: np.ndarray, lines: list[TextLineResult], page_number: int) -> list[RawTable]:
    """Detect ruled tables first; only then consider a lower-confidence text layout."""
    height, width = image.shape[:2]
    words = _line_words(lines)
    ruled = _ruled_tables(image, words, page_number)
    if ruled:
        return ruled
    return _borderless_table(words, page_number, width)
