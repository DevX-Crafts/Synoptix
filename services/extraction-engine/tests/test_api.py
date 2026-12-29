from __future__ import annotations

import time
from pathlib import Path
from threading import Event

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from synoptix_engine.config import Settings
from synoptix_engine.core.errors import JobCancelledError
from synoptix_engine.api import create_app
from synoptix_engine.ocr.tesseract import get_default_ocr_engine
from packages.contracts.schemas import (
    ElementIdSchema,
    ExportSchema,
    ExtractionRequestSchema,
    ExtractionResultSchema,
)


@pytest.fixture
def api_client(tmp_path: Path):
    app = create_app(Settings.from_env(data_dir=tmp_path / "api-data", max_workers=1))
    with TestClient(app) as client:
        yield client


def _upload(client: TestClient, image_path: Path) -> dict:
    with image_path.open("rb") as image:
        response = client.post(
            "/api/v1/documents",
            files={"file": (image_path.name, image, "image/png")},
        )
    assert response.status_code == 201, response.text
    return response.json()


def _wait_for_job(client: TestClient, job_id: str) -> dict:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        response = client.get(f"/api/v1/extractions/{job_id}")
        assert response.status_code == 200
        job = response.json()
        if job["status"] in {"completed", "failed", "cancelled"}:
            return job
        time.sleep(0.05)
    pytest.fail(f"Extraction job {job_id} did not finish before the test timeout.")


def test_document_extraction_result_and_export_match_contracts(
    api_client: TestClient, ocr_image: Path
) -> None:
    ocr = get_default_ocr_engine()
    if not ocr.availability().available or "eng" not in ocr.availability().languages:
        pytest.skip("Tesseract with English language data is required for API extraction integration.")

    document = _upload(api_client, ocr_image)
    assert api_client.get(f"/api/v1/documents/{document['id']}").status_code == 200

    request_payload = {"document_id": document["id"], "extraction_type": "text"}
    Draft202012Validator(ExtractionRequestSchema).validate(request_payload)
    started = api_client.post("/api/v1/extractions", json=request_payload)
    assert started.status_code == 202, started.text
    job_id = started.json()["job_id"]
    assert _wait_for_job(api_client, job_id)["status"] == "completed"

    response = api_client.get(f"/api/v1/extractions/{job_id}/result")
    assert response.status_code == 200, response.text
    result = response.json()
    Draft202012Validator(ExtractionResultSchema).validate(result)
    assert "SYNOPTIX OCR 4821" in " ".join(line["text"] for line in result["text"])
    if result["text"]:
        Draft202012Validator(ElementIdSchema).validate(result["text"][0])

    exported = api_client.post("/api/v1/exports", json={"job_id": job_id, "format": "json"})
    assert exported.status_code == 200, exported.text
    export = exported.json()
    Draft202012Validator(ExportSchema).validate(export)
    downloaded = api_client.get(export["download_url"])
    assert downloaded.status_code == 200
    assert downloaded.json()["job_id"] == job_id

    deleted = api_client.delete(f"/api/v1/documents/{document['id']}")
    assert deleted.status_code == 200
    assert api_client.get(f"/api/v1/documents/{document['id']}").status_code == 404


def test_cancellation_endpoint_stops_active_job(api_client: TestClient, ocr_image: Path) -> None:
    runtime = api_client.app.state.runtime
    started_processing = Event()

    def wait_for_cancellation(*_args, cancel_event: Event, **_kwargs):
        started_processing.set()
        cancel_event.wait(timeout=5)
        raise JobCancelledError()

    runtime.pipeline.extract = wait_for_cancellation
    document = _upload(api_client, ocr_image)
    started = api_client.post(
        "/api/v1/extractions",
        json={"document_id": document["id"], "extraction_type": "text"},
    )
    assert started.status_code == 202, started.text
    job_id = started.json()["job_id"]
    assert started_processing.wait(timeout=5)

    cancelled = api_client.post(f"/api/v1/extractions/{job_id}/cancel")
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"
    assert _wait_for_job(api_client, job_id)["status"] == "cancelled"
