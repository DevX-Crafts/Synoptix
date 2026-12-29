# Synoptix API Contract

This directory is the integration boundary between the TypeScript clients (`@synoptix/types`,
`@synoptix/api-client`) and the Python extraction engine (`services/extraction-engine`).
Canonical JSON schemas owned by the engine team live in `packages/contracts/schemas/`.

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Engine liveness and version |
| `GET` | `/api/v1/capabilities` | Supported formats, extraction types, OCR languages, export formats |
| `POST` | `/api/v1/documents` | Multipart upload (`file`, optional `name`) |
| `GET` | `/api/v1/documents/{document_id}` | Document metadata |
| `DELETE` | `/api/v1/documents/{document_id}` | Delete uploaded document |
| `POST` | `/api/v1/extractions` | Create extraction job |
| `GET` | `/api/v1/extractions/{job_id}` | Job status and progress |
| `GET` | `/api/v1/extractions/{job_id}/result` | Completed extraction result |
| `POST` | `/api/v1/extractions/{job_id}/cancel` | Cancel job |
| `POST` | `/api/v1/exports` | Export structured data |

## Compatibility handling in `@synoptix/api-client`

The client normalizes real backend responses without fabricating values:

- Document IDs: `id` or `document_id`; filenames: `filename` or `name`.
- Supported formats: `supported_formats` or `formats` (leading dots stripped).
- Job IDs: `job_id` or `id`; statuses: `queued`, `running`/`processing`, `completed`, `failed`, `cancelled`.
- Results: either explicit `text`, `tables`, `charts`, `evidence` arrays or an `elements` array with
  `type`, `page`, `bbox`, `original_value`, `normalized_value`, `confidence`, `provenance`, `method`.
- Bounding boxes: `{x, y, width, height}` or `[x, y, width, height]` (also `x1/y1/x2/y2` objects).
  Values greater than 1 are treated as page pixel coordinates; normalized coordinates use `[0, 1]` fractions.
- Request signatures: JSON body first, with automatic retry using query parameters on FastAPI
  `422 Field required` validation errors (for `/extractions` and `/exports`).
- Exports: `download_url`, text `content`, base64 `content`, or structured JSON `content`.

When the engine is unavailable or returns an incompatible shape, the UI displays an explicit
unavailable/error state rather than demo data.
