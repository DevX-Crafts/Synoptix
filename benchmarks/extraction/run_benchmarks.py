from __future__ import annotations

import json
import platform
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
import psutil
from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[2]
ENGINE_SRC = ROOT / "services" / "extraction-engine" / "src"
if str(ENGINE_SRC) not in sys.path:
    sys.path.insert(0, str(ENGINE_SRC))

from synoptix_engine.charts import detect_charts
from synoptix_engine.config import Settings
from synoptix_engine.core.extraction import ExtractionPipeline


def levenshtein(left: str, right: str) -> int:
    previous = list(range(len(right) + 1))
    for i, left_char in enumerate(left, 1):
        current = [i]
        for j, right_char in enumerate(right, 1):
            current.append(
                min(
                    current[-1] + 1,
                    previous[j] + 1,
                    previous[j - 1] + (left_char != right_char),
                )
            )
        previous = current
    return previous[-1]


def main() -> int:
    ground_truth = json.loads((ROOT / "benchmarks" / "extraction" / "ground_truth.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="synoptix-benchmarks-") as temporary:
        temporary_path = Path(temporary)
        image_path = temporary_path / "ocr-4821.png"
        image = Image.new("RGB", (1000, 220), "white")
        ImageDraw.Draw(image).text(
            (35, 60),
            ground_truth["image"]["text"],
            fill="black",
            font=ImageFont.load_default(size=46),
        )
        image.save(image_path)

        pdf_path = temporary_path / "native-text.pdf"
        pdf = canvas.Canvas(str(pdf_path))
        pdf.drawString(72, 720, ground_truth["pdf"]["text"])
        pdf.save()

        chart_path = temporary_path / "bar-chart.png"
        chart = np.full((400, 500, 3), 255, dtype=np.uint8)
        cv2.line(chart, (80, 60), (80, 320), (20, 20, 20), 3)
        cv2.line(chart, (80, 320), (450, 320), (20, 20, 20), 3)
        for x, top in ((140, 170), (230, 120), (320, 205)):
            cv2.rectangle(chart, (x, top), (x + 45, 318), (35, 95, 200), -1)
        cv2.imwrite(str(chart_path), chart)

        settings = Settings.from_env(
            data_dir=temporary_path / "engine-data",
            auto_rotate=False,
        )
        pipeline = ExtractionPipeline(settings)
        availability = pipeline.ocr.availability()
        process = psutil.Process()
        results: dict[str, object] = {
            "engine_version": "0.1.0-alpha.1",
            "platform": platform.platform(),
            "python": platform.python_version(),
            "ocr_available": availability.available,
            "ocr_languages": availability.languages,
            "ground_truth": ground_truth,
            "fixtures": {},
        }

        if availability.available and "eng" in availability.languages:
            started = time.perf_counter()
            before = process.memory_info().rss
            image_result = pipeline.extract(
                image_path,
                document_id="benchmark-image",
                job_id="benchmark-image-job",
                config={"options": {"extract_text": True, "extract_tables": False, "extract_charts": False}},
            )
            elapsed = (time.perf_counter() - started) * 1000
            recognized = " ".join(line.text for line in image_result.text)
            reference = ground_truth["image"]["text"]
            results["fixtures"]["image_ocr"] = {
                "exact_match": recognized == reference,
                "character_error": levenshtein(reference, recognized),
                "character_error_rate": levenshtein(reference, recognized) / max(len(reference), 1),
                "duration_ms": round(elapsed, 3),
                "memory_delta_bytes": process.memory_info().rss - before,
                "recognized_text": recognized,
            }
        else:
            results["fixtures"]["image_ocr"] = {
                "status": "skipped",
                "reason": "Tesseract and English language data are required.",
            }

        started = time.perf_counter()
        pdf_result = pipeline.extract(
            pdf_path,
            document_id="benchmark-pdf",
            job_id="benchmark-pdf-job",
            config={"options": {"extract_text": True, "extract_tables": False, "extract_charts": False}},
        )
        pdf_elapsed = (time.perf_counter() - started) * 1000
        pdf_text = " ".join(line.text for line in pdf_result.text)
        results["fixtures"]["native_pdf"] = {
            "text_match": ground_truth["pdf"]["text"] in pdf_text,
            "duration_ms": round(pdf_elapsed, 3),
            "page_sources": [page.source for page in pdf_result.pages],
            "text_sources": [page.text_source for page in pdf_result.pages],
        }

        chart_array = cv2.imread(str(chart_path))
        chart_elements = detect_charts(chart_array, [], page=1, document_id="benchmark-chart")
        results["fixtures"]["chart"] = {
            "candidate_count": len(chart_elements),
            "types": [item.chart_type for item in chart_elements],
            "statuses": [item.extraction_status for item in chart_elements],
            "series_were_fabricated": any(item.series for item in chart_elements),
        }

    output_dir = ROOT / "benchmarks" / "extraction" / "results"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "latest.json"
    output_path.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
