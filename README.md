<div align="center">

<img src="assets/readme/synoptix-logo.svg" alt="Synoptix logo" width="128">

# SYNOPTIX

### Visual Data Intelligence

**Turn images and PDFs into structured, source-linked data.**

[Documentation](https://devx-crafts.github.io/Synoptix/) · [Quick Start](https://devx-crafts.github.io/Synoptix/docs/quickstart/) · [GitHub Releases](https://github.com/Devx-Crafts/Synoptix/releases) · [Source](https://github.com/Devx-Crafts/Synoptix)

[![CI](https://github.com/Devx-Crafts/Synoptix/actions/workflows/ci.yml/badge.svg)](https://github.com/Devx-Crafts/Synoptix/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.1.0--alpha.1-4f79df.svg)](https://github.com/DevX-Crafts/Synoptix/releases)

</div>

<img src="assets/readme/synoptix-banner.svg" alt="Synoptix visual data intelligence banner" width="100%">

## What Synoptix is

Synoptix is a local-first visual document extraction workspace. The repository currently provides:

- a Next.js web workspace;
- a local Python/FastAPI extraction engine;
- Tesseract OCR for images and scanned PDFs;
- native PDF text extraction;
- ruled and heuristic table detection;
- conservative chart-region and chart-family candidates;
- normalized evidence with bounding boxes and provenance;
- JSON, CSV and XLSX exports.

The web interface never invents extraction results. It requires a reachable compatible engine and shows explicit unavailable or error states.

<img src="assets/readme/extraction-pipeline.svg" alt="Synoptix extraction pipeline" width="100%">

## Supported formats

<img src="assets/readme/supported-formats.svg" alt="Synoptix supported input and output formats" width="100%">

### Inputs

`BMP`, `JPEG`, `PNG`, `TIFF`, `WebP`, and `PDF`. The engine also advertises limits and supported formats through `GET /api/v1/capabilities`.

### Outputs

`JSON`, `CSV`, and `XLSX`.

Chart numeric values are **not fabricated**. Chart extraction currently reports uncertain candidates until axis calibration and series mapping exist.

## Quick start

### 1. Install workspace dependencies

Requirements:

- Node.js 22+
- pnpm 11+
- Python 3.11+
- `uv`
- Tesseract 5 with the required language packs

```sh
pnpm install
```

### 2. Start the local extraction engine

```sh
uv sync --project services/extraction-engine --locked --extra dev
uv run --project services/extraction-engine synoptix-engine --host 127.0.0.1 --port 8000
```

### 3. Start the workspace

```sh
pnpm dev
```

Open `http://localhost:3000`.

### 4. Start the documentation site

```sh
pnpm dev:docs
```

Open `http://localhost:3001`.

## API and engine lifecycle

The implemented API includes:

```text
GET    /api/v1/health
GET    /api/v1/capabilities
POST   /api/v1/documents
GET    /api/v1/documents/{document_id}
DELETE /api/v1/documents/{document_id}
POST   /api/v1/extractions
GET    /api/v1/extractions/{job_id}
GET    /api/v1/extractions/{job_id}/result
POST   /api/v1/extractions/{job_id}/cancel
POST   /api/v1/exports
```

See the [API reference](https://devx-crafts.github.io/Synoptix/docs/reference/api/) and [contract notes](packages/contracts/README.md).

## Architecture

<img src="assets/readme/architecture.svg" alt="Synoptix local-first architecture" width="100%">

```text
Web workspace
  -> typed API client
  -> loopback or explicitly configured local engine
  -> OCR / PDF / table / chart analyzers
  -> source-linked result model
  -> JSON / CSV / XLSX export
```

## Repository structure

```text
apps/
  web/                  Next.js extraction workspace
  docs/                 Static documentation and landing website
packages/
  api-client/           Typed HTTP client
  types/                Shared result contracts
  ui/                   Shared UI components
  config/               TypeScript and design configuration
services/
  extraction-engine/    FastAPI local extraction engine
benchmarks/
  extraction/           Reproducible generated fixtures
assets/
  readme/               GitHub README assets
scripts/                Checksums and release-note helpers
```

## Quality checks

```sh
pnpm typecheck
pnpm lint
pnpm test
pnpm build
```

Engine checks:

```sh
uv sync --project services/extraction-engine --locked --extra dev
uv run --project services/extraction-engine pytest services/extraction-engine/tests -q
uv run --project services/extraction-engine ruff check services/extraction-engine/src services/extraction-engine/tests
```

Live integration against a running engine:

```sh
uv run --project services/extraction-engine python scripts/check-extraction-engine.py
```

## Benchmark status

The latest benchmark was generated from real fixtures:

| Fixture | Result |
| --- | --- |
| OCR image | Exact text match: `SYNOPTIX OCR 4821` |
| Native PDF | Text match and `digital` page source |
| Chart candidate | One bar candidate; uncertain; no series fabricated |

Full methodology and reproduction: [benchmarks/extraction/README.md](benchmarks/extraction/README.md).

## Platform support

| Platform | Status |
| --- | --- |
| Web workspace | Implemented |
| Local extraction engine | Implemented |
| Desktop Tauri shell | Planned / not yet built |
| Android | Planned / no offline extraction |
| iOS | Planned / no offline extraction |

No installer, signed package or published release artifact is claimed until it exists in a verified release.

## Documentation

- [Documentation home](https://devx-crafts.github.io/Synoptix/)
- [Architecture](https://devx-crafts.github.io/Synoptix/docs/developers/architecture/)
- [Supported formats](https://devx-crafts.github.io/Synoptix/docs/reference/formats/)
- [Result model](https://devx-crafts.github.io/Synoptix/docs/reference/result-model/)
- [Platform status](https://devx-crafts.github.io/Synoptix/docs/developers/platforms/)

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md), follow the [Code of Conduct](CODE_OF_CONDUCT.md), and use the repository issue and pull request templates.

## Security and privacy

Review [SECURITY.md](SECURITY.md). Uploaded documents are sent only to the configured engine endpoint. Browser local storage holds workspace metadata and edits, not document binaries.

## License

Apache-2.0. See [LICENSE](LICENSE).

---

<div align="center">
Built by <a href="https://github.com/Devx-Crafts">Devx-Crafts</a>.
</div>
