"""Exercise a running local Synoptix engine with real HTTP requests."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import httpx
from PIL import Image, ImageDraw


ENGINE_URL = os.environ.get("SYNOPTIX_ENGINE_URL", "http://127.0.0.1:8000").rstrip("/")


def request(method: str, path: str, *, content=None, headers=None) -> tuple[int, object]:
    req = urllib.request.Request(
        ENGINE_URL + path,
        data=content,
        headers=headers or {},
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            body = response.read()
            status = response.status
    except urllib.error.HTTPError as response:
        body = response.read()
        status = response.code
    if not body:
        return status, None
    try:
        return status, json.loads(body)
    except json.JSONDecodeError:
        return status, body


def wait_for_job(job_id: str) -> dict:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        status, payload = request("GET", f"/api/v1/extractions/{job_id}")
        if status != 200:
            raise RuntimeError(f"Status request failed ({status}): {payload}")
        if not isinstance(payload, dict):
            raise RuntimeError("Status response was not a JSON object.")
        if payload["status"] in {"completed", "failed", "cancelled"}:
            return payload
        time.sleep(0.1)
    raise TimeoutError("Extraction job did not complete before the timeout.")


def main() -> int:
    status, payload = request("GET", "/api/v1/health")
    if status != 200:
        raise RuntimeError(f"Engine is unavailable ({status}): {payload}")

    status, payload = request("GET", "/api/v1/capabilities")
    if status != 200 or not isinstance(payload, dict):
        raise RuntimeError(f"Capabilities request failed ({status}): {payload}")

    with tempfile.TemporaryDirectory(prefix="synoptix-integration-") as temporary:
        image_path = Path(temporary) / "generated-ocr.png"
        image = Image.new("RGB", (1000, 220), "white")
        ImageDraw.Draw(image).text((35, 60), "SYNOPTIX INTEGRATION", fill="black")
        image.save(image_path)

        with image_path.open("rb") as file:
            upload = httpx.post(
                ENGINE_URL + "/api/v1/documents",
                files={"file": (image_path.name, file, "image/png")},
                timeout=30,
            )
        if upload.status_code != 201:
            raise RuntimeError(f"Upload failed ({upload.status_code}): {upload.text}")
        document = upload.json()

        started = httpx.post(
            ENGINE_URL + "/api/v1/extractions",
            json={"document_id": document["id"], "extraction_type": "text"},
            timeout=30,
        )
        if started.status_code != 202:
            raise RuntimeError(f"Extraction failed ({started.status_code}): {started.text}")
        job_id = started.json()["job_id"]

        job = wait_for_job(job_id)
        if job["status"] != "completed":
            raise RuntimeError(f"Extraction did not complete: {job}")

        result = httpx.get(
            ENGINE_URL + f"/api/v1/extractions/{job_id}/result",
            timeout=30,
        )
        if result.status_code != 200:
            raise RuntimeError(f"Result request failed ({result.status_code}): {result.text}")
        result_payload = result.json()

        exported = httpx.post(
            ENGINE_URL + "/api/v1/exports",
            json={"job_id": job_id, "format": "json"},
            timeout=30,
        )
        if exported.status_code != 200:
            raise RuntimeError(f"Export failed ({exported.status_code}): {exported.text}")

        deleted = httpx.delete(
            ENGINE_URL + f"/api/v1/documents/{document['id']}",
            timeout=30,
        )
        if deleted.status_code != 200:
            raise RuntimeError(f"Delete failed ({deleted.status_code}): {deleted.text}")

    print(
        json.dumps(
            {
                "health": payload,
                "document_deleted": True,
                "job_status": job["status"],
                "text_line_count": len(result_payload.get("text", [])),
                "export_status": exported.status_code,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
