from __future__ import annotations

import cv2
import numpy as np

from synoptix_engine.charts import detect_charts


def test_bar_chart_is_identified_without_fabricating_values() -> None:
    image = np.full((400, 500, 3), 255, dtype=np.uint8)
    cv2.line(image, (80, 60), (80, 320), (20, 20, 20), 3)
    cv2.line(image, (80, 320), (450, 320), (20, 20, 20), 3)
    for x, top in ((140, 170), (230, 120), (320, 205)):
        cv2.rectangle(image, (x, top), (x + 45, 318), (35, 95, 200), -1)

    charts = detect_charts(image, [], page=1, document_id="fixture")

    assert len(charts) == 1
    assert charts[0].chart_type == "bar"
    assert charts[0].extraction_status == "uncertain"
    assert charts[0].series == []
    assert charts[0].confidence is None
    assert charts[0].axis_calibration["calibrated"] is False
    assert charts[0].warnings


def test_blank_page_does_not_create_chart_result() -> None:
    charts = detect_charts(
        np.full((500, 500, 3), 255, dtype=np.uint8),
        [],
        page=1,
        document_id="fixture",
    )
    assert charts == []
