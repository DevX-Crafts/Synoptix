from __future__ import annotations

from pathlib import Path

from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from synoptix_engine.config import Settings
from synoptix_engine.core.extraction import ExtractionPipeline


def write_digital_pdf(path: Path) -> None:
    page = canvas.Canvas(str(path), pagesize=(612, 792))
    page.setFont("Helvetica", 20)
    page.drawString(72, 700, "Digital report total 4821")
    page.save()


def write_scanned_pdf(path: Path, image_path: Path) -> None:
    page = canvas.Canvas(str(path), pagesize=(1000, 220))
    page.drawImage(ImageReader(str(image_path)), 0, 0, width=1000, height=220)
    page.save()


def test_digital_pdf_prefers_native_text(tmp_path: Path) -> None:
    pdf_path = tmp_path / "digital.pdf"
    write_digital_pdf(pdf_path)
    settings = Settings.from_env(data_dir=tmp_path / "data", auto_rotate=False)

    result = ExtractionPipeline(settings).extract(
        pdf_path, document_id="digital-doc", job_id="digital-job"
    )

    assert result.pages[0].source == "digital"
    assert result.pages[0].text_source == "native"
    assert "Digital report total 4821" in " ".join(line.text for line in result.text)
    assert result.text[0].confidence is None


def test_scanned_pdf_uses_local_ocr(ocr_image: Path, tmp_path: Path) -> None:
    pdf_path = tmp_path / "scanned.pdf"
    write_scanned_pdf(pdf_path, ocr_image)
    settings = Settings.from_env(data_dir=tmp_path / "data", auto_rotate=False)
    extractor = ExtractionPipeline(settings)
    if not extractor.ocr.availability().available or "eng" not in extractor.ocr.availability().languages:
        import pytest

        pytest.skip("Tesseract with English language data is required for OCR integration tests.")

    result = extractor.extract(pdf_path, document_id="scanned-doc", job_id="scanned-job")

    assert result.pages[0].source == "scanned"
    assert result.pages[0].text_source == "ocr"
    assert "SYNOPTIX OCR 4821" in " ".join(line.text for line in result.text)
