"""Conservative chart-region and chart-family detection.

The detector does not infer data values. A chart is marked uncertain until a
separate calibrated reader can map visible marks to labeled axes.
"""

from __future__ import annotations

import cv2
import numpy as np

from synoptix_engine.schemas.result import BBox, ChartResult, TextLineResult
from synoptix_engine.utilities.geometry import Box


def _hough_segments(gray: np.ndarray) -> list[tuple[int, int, int, int]]:
    edges = cv2.Canny(gray, 60, 180)
    height, width = gray.shape[:2]
    minimum = max(24, min(width, height) // 8)
    detected = cv2.HoughLinesP(
        edges,
        rho=1,
        theta=np.pi / 180,
        threshold=max(20, minimum // 2),
        minLineLength=minimum,
        maxLineGap=max(6, minimum // 10),
    )
    return [tuple(int(value) for value in line[0]) for line in detected] if detected is not None else []


def _plot_box(segments: list[tuple[int, int, int, int]], width: int, height: int) -> Box | None:
    minimum_axis = min(width, height) * 0.18
    horizontal = [
        line
        for line in segments
        if abs(line[3] - line[1]) <= max(3, height * 0.008)
        and abs(line[2] - line[0]) >= minimum_axis
    ]
    vertical = [
        line
        for line in segments
        if abs(line[2] - line[0]) <= max(3, width * 0.008)
        and abs(line[3] - line[1]) >= minimum_axis
    ]
    candidates: list[Box] = []
    tolerance = max(6.0, min(width, height) * 0.02)
    for hline in horizontal:
        hy = (hline[1] + hline[3]) / 2
        hx1, hx2 = sorted((hline[0], hline[2]))
        for vline in vertical:
            vx = (vline[0] + vline[2]) / 2
            vy1, vy2 = sorted((vline[1], vline[3]))
            if hx1 - tolerance <= vx <= hx2 + tolerance and vy1 - tolerance <= hy <= vy2 + tolerance:
                plot = Box.from_xyxy(
                    max(0.0, vx), max(0.0, vy1), min(float(width), hx2), min(float(height), hy)
                ).clamp(width, height)
                if plot.width >= width * 0.12 and plot.height >= height * 0.12:
                    candidates.append(plot)
    return max(candidates, key=lambda box: box.area, default=None)


def _pie_candidate(image: np.ndarray) -> Box | None:
    height, width = image.shape[:2]
    scale = min(1.0, 900.0 / max(width, height))
    small = cv2.resize(image, (max(1, round(width * scale)), max(1, round(height * scale)))) if scale < 1 else image
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV) if small.ndim == 3 else None
    if hsv is None:
        return None
    saturated = cv2.inRange(hsv, np.array([0, 65, 55]), np.array([179, 255, 255]))
    contours, _ = cv2.findContours(saturated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    candidates: list[Box] = []
    small_height, small_width = saturated.shape[:2]
    for contour in contours:
        area = cv2.contourArea(contour)
        if area < small_width * small_height * 0.006:
            continue
        perimeter = cv2.arcLength(contour, True)
        if perimeter <= 0:
            continue
        circularity = 4 * np.pi * area / (perimeter * perimeter)
        x, y, w, h = cv2.boundingRect(contour)
        ratio = min(w, h) / max(w, h, 1)
        if circularity < 0.62 or ratio < 0.75:
            continue
        candidates.append(Box(x / scale, y / scale, w / scale, h / scale).clamp(width, height))
    return max(candidates, key=lambda box: box.area, default=None)


def _chart_family(image: np.ndarray, plot: Box | None, pie: Box | None, segments) -> tuple[str, Box] | None:
    if pie is not None:
        return "pie", pie
    if plot is None:
        return None
    x1, y1 = max(0, int(plot.x)), max(0, int(plot.y))
    x2, y2 = min(image.shape[1], int(plot.x2)), min(image.shape[0], int(plot.y2))
    region = image[y1:y2, x1:x2]
    if region.size == 0:
        return None

    if region.ndim == 3:
        hsv = cv2.cvtColor(region, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, np.array([0, 55, 45]), np.array([179, 255, 255]))
    else:
        mask = cv2.threshold(region, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    components = [
        (int(x), int(y), int(w), int(h), int(area))
        for x, y, w, h, area in stats[1:]
        if area >= max(8, region.shape[0] * region.shape[1] * 0.00008)
    ]
    bars = [component for component in components if component[3] >= component[2] * 1.25]
    column_ink = np.where((mask > 0).sum(axis=0) >= max(8, region.shape[0] * 0.15))[0].tolist()
    column_groups = 0
    previous = -2
    for position in column_ink:
        if position > previous + 1:
            column_groups += 1
        previous = position
    if len(bars) >= 2 or column_groups >= 2:
        return "bar", plot
    compact = [component for component in components if 0.55 <= component[2] / max(component[3], 1) <= 1.8]
    if len(compact) >= 4:
        return "scatter", plot

    diagonal = 0
    for x_a, y_a, x_b, y_b in segments:
        if x1 <= x_a <= x2 and y1 <= y_a <= y2 and x1 <= x_b <= x2 and y1 <= y_b <= y2:
            if abs(y_b - y_a) > max(3, abs(x_b - x_a) * 0.08):
                diagonal += 1
    if diagonal >= 2:
        return "line", plot
    return "unsupported", plot


def detect_charts(
    image: np.ndarray,
    lines: list[TextLineResult],
    *,
    page: int,
    document_id: str,
) -> list[ChartResult]:
    """Return only visually supported candidate regions, with values left unclaimed."""
    height, width = image.shape[:2]
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    segments = _hough_segments(gray)
    plot = _plot_box(segments, width, height)
    pie = _pie_candidate(image)
    family = _chart_family(image, plot, pie, segments)
    if family is None:
        return []
    chart_type, box = family
    if box.area < width * height * 0.015:
        return []

    candidate_labels = [
        line.text
        for line in lines
        if line.page == page
        and line.text.strip()
        and box.x - width * 0.08 <= line.bbox_pixels.x <= box.x2 + width * 0.08
        and box.y - height * 0.08 <= line.bbox_pixels.y <= box.y2 + height * 0.08
    ]
    reason = (
        "Chart-like marks were detected, but this result does not claim numeric values because "
        "axis/tick calibration and series mapping have not been established."
    )
    return [
        ChartResult(
            id=f"chart-p{page}-1",
            element_type="chart",
            type="chart",
            source_document_id=document_id,
            page=page,
            bbox=BBox(**box.normalize(width, height)),
            bbox_pixels=BBox(**box.to_dict(2)),
            original_value=None,
            normalized_value=None,
            extraction_method="opencv_chart_region_detection",
            method="opencv_chart_region_detection",
            confidence=None,
            provenance="hypothesis",
            warnings=[reason],
            supporting_evidence=[
                {
                    "type": "visual_detection",
                    "horizontal_or_diagonal_segments": len(segments),
                    "candidate_text_labels": candidate_labels,
                    "axis_calibration_available": False,
                }
            ],
            chart_type=chart_type,
            extraction_status="uncertain" if chart_type != "unsupported" else "unsupported",
            labels=candidate_labels,
            axis_calibration={"calibrated": False, "reason": reason},
        )
    ]
