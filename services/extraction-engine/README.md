# Synoptix Extraction Engine

The Synoptix engine processes images and PDFs locally. OCR uses the installed Tesseract executable; no document is sent to a hosted service.

## Requirements

- Python 3.11+
- `uv`
- Tesseract OCR 5.x with the `eng` language data (install additional language packs locally when needed)

Tesseract is discovered from `PATH` or common install locations. Set `SYNOPTIX_TESSERACT_CMD` to an explicit executable path when required. OCR languages are configured with `SYNOPTIX_OCR_LANGUAGES=eng,deu`.

## Install and run

From the repository root:

```sh
uv sync --project services/extraction-engine --extra dev
uv run --project services/extraction-engine synoptix-engine --host 127.0.0.1 --port 8000
```

The server binds to loopback by default. Do not expose it to an untrusted network: it accepts local document uploads and has no authentication layer.

Configuration is read from `SYNOPTIX_*` environment variables. `SYNOPTIX_DATA_DIR` selects the local document and export storage root. Upload size, image pixel, PDF page, worker, DPI, OCR timeout, and retention limits are configurable; see `synoptix_engine.config.Settings`.

## API

- `GET /api/v1/health` — engine and OCR availability.
- `GET /api/v1/capabilities` — formats, options, languages and limits.
- `POST /api/v1/documents` — multipart upload using the `file` field.
- `GET /api/v1/documents/{document_id}` and `DELETE /api/v1/documents/{document_id}` — document metadata and deletion.
- `POST /api/v1/extractions` — JSON `CreateExtractionRequest`; returns a local job identifier.
- `GET /api/v1/extractions/{job_id}` — progress and status.
- `GET /api/v1/extractions/{job_id}/result` — evidence-backed result after successful completion.
- `POST /api/v1/extractions/{job_id}/cancel` — cancel a queued or active job.
- `POST /api/v1/exports` — export a completed result as JSON, CSV, or XLSX.

Coordinates use normalized page fractions with a top-left origin. Every extracted element includes a normalized bounding box and, when applicable, its pixel-space counterpart. A missing confidence remains `null`; heuristic table/chart structure is labeled and accompanied by warnings.

## Development and validation

```sh
uv sync --project services/extraction-engine --extra dev
uv run --project services/extraction-engine pytest
uv run --project services/extraction-engine ruff check services/extraction-engine/src services/extraction-engine/tests
uv run --project services/extraction-engine synoptix-engine
```

Tests generate synthetic image/PDF fixtures with explicit expected values. They exercise the real local Tesseract and PDF/image libraries rather than returning canned extraction results.

## Data lifecycle

Uploaded source files are stored below the configured data directory until explicitly deleted or removed by retention cleanup. Exports are temporary and expire according to `SYNOPTIX_EXPORT_TTL_SECONDS`. Back up or clear that directory using normal filesystem tools; do not place private documents in the source repository.
