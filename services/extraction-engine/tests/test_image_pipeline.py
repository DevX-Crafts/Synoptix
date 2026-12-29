from __future__ import annotations

from pathlib import Path
from threading import Event

import pytest

from synoptix_engine.config import Settings
from synoptix_engine.core.errors import JobCancelledError
from synoptix_engine.core.extraction import ExtractionPipeline


def pipeline(tmp_path: Path) -> ExtractionPipeline:
    return ExtractionPipeline(Settings.from_env(data_dir=tmp_path / "engine-data", auto_rotate=False))


def test_image_ocr_uses_real_tesseract_and_returns_page_evidence(ocr_image: Path, tmp_path: Path) -> None:
    extractor = pipeline(tmp_path)
    if not extractor.ocr.availability().available or "eng" not in extractor.ocr.availability().languages:
        pytest.skip("Tesseract with English language data is required for OCR integration tests.")

    result = extractor.extract(ocr_image, document_id="fixture-doc", job_id="fixture-job")

    assert result.text
    assert "SYNOPTIX OCR 4821" in " ".join(line.text for line in result.text)
    assert result.pages[0].source == "image"
    assert result.pages[0].text_source == "ocr"
    assert len(result.evidence) == len(result.text)
    for line in result.text:
        box = line.bbox
        assert 0 <= box.x <= 1 and 0 <= box.y <= 1
        assert 0 < box.width <= 1 and 0 < box.height <= 1
        assert line.confidence is None or 0 <= line.confidence <= 1


def test_page_selection_rejects_pages_outside_document(ocr_image: Path, tmp_path: Path) -> None:
    with pytest.raises(Exception, match="Page selection"):
        pipeline(tmp_path).extract(
            ocr_image,
            document_id="fixture-doc",
            job_id="fixture-job",
            config={"options": {"pages": [2]}},
        )


def test_cancellation_is_reported_before_processing_pages(
    ocr_image: Path, tmp_path: Path
) -> None:
    cancelled = Event()
    cancelled.set()
    with pytest.raises(JobCancelledError):
        pipeline(tmp_path).extract(
            ocr_image,
            document_id="fixture-doc",
            job_id="fixture-job",
            cancel_event=cancelled,
        )
