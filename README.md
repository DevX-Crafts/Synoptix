<div align="center">

<img src="apps/docs/public/diagrams/Synoptix-logo.png" alt="Synoptix" width="360">

# SYNOPTIX

<p><strong>Visual Data Intelligence</strong></p>

<p>
  <strong>English</strong>
  &nbsp;&nbsp;|&nbsp;&nbsp;
  <a href="https://devx-crafts.github.io/Synoptix/">Documentation</a>
  · <a href="#quick-start">Quick Start</a>
  · <a href="https://github.com/DevX-Crafts/Synoptix/releases">Releases</a>
</p>

<p>
  <a href="https://github.com/DevX-Crafts/Synoptix"><img src="https://img.shields.io/github/stars/DevX-Crafts/Synoptix?style=flat&logo=github&label=Stars&labelColor=555&color=4f79df" alt="GitHub Stars"></a>
  <a href="https://github.com/DevX-Crafts/Synoptix"><img src="https://img.shields.io/github/forks/DevX-Crafts/Synoptix?style=flat&logo=github&label=Forks&labelColor=555&color=4f79df" alt="GitHub Forks"></a>
  <a href="https://github.com/DevX-Crafts/Synoptix/actions/workflows/ci.yml"><img src="https://github.com/DevX-Crafts/Synoptix/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/DevX-Crafts/Synoptix/actions/workflows/release.yml"><img src="https://github.com/DevX-Crafts/Synoptix/actions/workflows/release.yml/badge.svg" alt="Release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue.svg?style=flat&labelColor=555" alt="License"></a>
</p>

</div>

# Overview

Turn images and PDFs into **structured, source-linked text and table data** with a local-first extraction engine.

Synoptix separates source evidence from extracted values, so operators can inspect normalized bounding boxes,
provenance and confidence alongside recognized content before exporting a result.

The web workspace requires a running compatible engine. It does not provide mock extraction results, hosted OCR,
offline mobile extraction or fake chart values.

## Current capabilities

- **Image OCR** — local Tesseract OCR for PNG, JPEG, TIFF, WebP and BMP documents.
- **PDF understanding** — native text extraction for digital PDFs and OCR for insufficient-text or scanned pages.
- **Table reconstruction** — ruled-grid detection and borderless word-cluster reconstruction.
- **Chart candidates** — conservative OpenCV chart-region detection with uncertain status and no fabricated series values.
- **Evidence** — normalized `[0..1]` bounding boxes, pixel-space boxes, methods, warnings and provenance.
- **Corrections** — browser-local result editing metadata for text and table cells.
- **Exports** — JSON, CSV and formula-safe XLSX output.
- **Local storage** — uploaded sources and exports remain in the configured engine data directory.

<img src="assets/readme/extraction-pipeline.svg" alt="Synoptix extraction workflow: upload, analyze, extract, verify, export" width="100%">

## Implemented status

| Area | Status |
| --- | --- |
| Web workspace | Implemented |
| Local FastAPI engine | Implemented |
| Image OCR | Implemented |
| Native and scanned PDF text | Implemented |
| Table detection and reconstruction | Implemented |
| Chart numeric-series extraction | Experimental / not implemented |
| JSON / CSV / XLSX exports | Implemented |
| Desktop Tauri shell | Planned / not yet verified |
| Android / iOS apps | Planned / no offline extraction |
| Published installers | Not available yet |

## Download Synoptix

Current source version: `v0.1.0-alpha.1` (alpha prerelease).

No public desktop or mobile installer binaries are published yet. Available platform status:

| Platform | Architecture | Status | Asset |
| --- | --- | --- | --- |
| Windows | x86_64 | In development | No verified MSI/NSIS installer yet |
| macOS | Apple Silicon / Intel | In development | No verified DMG yet |
| Linux | x86_64 | In development | No verified AppImage/DEB/RPM yet |
| Android | ABI-specific / universal | In development | No verified APK/AAB yet |
| iOS | Supported Xcode targets | In development | No verified archive/TestFlight release yet |
| Web / Docs | Static web assets | Available from source | [Quick Start](#quick-start) |

- [All releases and tags](https://github.com/DevX-Crafts/Synoptix/releases)
- [Latest stable release](https://github.com/DevX-Crafts/Synoptix/releases/latest)
- [All repository tags](https://github.com/DevX-Crafts/Synoptix/tags)
- [Downloads with direct published-asset links](https://devx-crafts.github.io/Synoptix/downloads/)
- [Current source tag](https://github.com/DevX-Crafts/Synoptix/tree/v0.1.0-alpha.1)

> Alpha, beta and release-candidate prereleases are not selected by `/releases/latest`. Use the specific tag or prerelease page.

## Screenshots and videos

The documentation site publishes real CI captures of the web workspace on Windows, macOS and Linux. Each capture runs
the application against its local engine health endpoint; none inserts sample extraction results. These are browser
captures and do not imply native desktop installers are available.

| Windows | macOS | Linux |
| --- | --- | --- |
| <img src="https://devx-crafts.github.io/Synoptix/media/showcase/windows.png" alt="Synoptix web workspace on Windows" width="100%"> | <img src="https://devx-crafts.github.io/Synoptix/media/showcase/macos.png" alt="Synoptix web workspace on macOS" width="100%"> | <img src="https://devx-crafts.github.io/Synoptix/media/showcase/linux.png" alt="Synoptix web workspace on Linux" width="100%"> |

Watch: [Windows](https://devx-crafts.github.io/Synoptix/media/showcase/windows.webm) ·
[macOS](https://devx-crafts.github.io/Synoptix/media/showcase/macos.webm) ·
[Linux](https://devx-crafts.github.io/Synoptix/media/showcase/linux.webm)
· [All screenshots and recordings](https://devx-crafts.github.io/Synoptix/showcase/)

## Quick Start

> [!TIP]
> The web app and static documentation do not run extraction by themselves. Start the local Python engine before uploading documents.

### Requirements

- Node.js 22+
- pnpm 11+
- Python 3.11+ and `uv`
- Tesseract OCR 5 for image/scanned-PDF recognition

### Install the workspace

```bash
pnpm install
```

### Start the extraction engine

```bash
uv sync --project services/extraction-engine --locked --extra dev
uv run --project services/extraction-engine synoptix-engine --host 127.0.0.1 --port 8000
```

Check engine availability:

```bash
curl http://127.0.0.1:8000/api/v1/health
curl http://127.0.0.1:8000/api/v1/capabilities
```

### Start the web workspace

In a second terminal:

```bash
pnpm dev
```

Open `http://localhost:3000`.

Configure another engine endpoint with `NEXT_PUBLIC_SYNOPTIX_ENGINE_URL` or the server-side equivalent documented in `.env.example`.

### Start the documentation website

```bash
pnpm dev:docs
```

Open `http://localhost:3001`.

## API Overview

The implemented REST interface is available under `/api/v1`:

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Engine liveness and OCR availability |
| `GET` | `/api/v1/capabilities` | Advertised formats, options and limits |
| `POST` | `/api/v1/documents` | Multipart document upload |
| `GET` | `/api/v1/documents/{document_id}` | Document metadata |
| `DELETE` | `/api/v1/documents/{document_id}` | Delete a stored document |
| `POST` | `/api/v1/extractions` | Create an extraction job |
| `GET` | `/api/v1/extractions/{job_id}` | Job status and progress |
| `GET` | `/api/v1/extractions/{job_id}/result` | Completed extraction result |
| `POST` | `/api/v1/extractions/{job_id}/cancel` | Request job cancellation |
| `POST` | `/api/v1/exports` | Create a JSON, CSV or XLSX export |

Full contract: [API reference](https://devx-crafts.github.io/Synoptix/docs/reference/api/).

## Supported formats

<img src="assets/readme/supported-formats.svg" alt="Supported Synoptix input and output formats" width="100%">

### Inputs

`BMP`, `JPEG`, `PNG`, `TIFF`, `WebP` and `PDF`.

Exact supported formats and limits are read from `GET /api/v1/capabilities`; the UI does not hardcode extraction options.

### Outputs

`JSON`, `CSV` and `XLSX`.

CSV and XLSX serializers protect spreadsheet formula cells. JSON exports preserve the result model, evidence and warnings.

## Architecture

<img src="assets/readme/architecture.svg" alt="Synoptix local-first architecture" width="100%">

```text
Document
  -> Next.js workspace
  -> typed API client
  -> local FastAPI engine
  -> OCR / PDF / table / chart analyzers
  -> normalized evidence result
  -> JSON / CSV / XLSX export
```

### Repository layout

```text
apps/
  web/                  Next.js extraction workspace
  docs/                 Static docs and landing website
  desktop/              Tauri shell and native integration scaffolding
packages/
  api-client/           Typed HTTP client
  types/                Shared TypeScript contracts
  ui/                   Shared UI primitives
  config/               Tokens and strict configuration
services/
  extraction-engine/    FastAPI Python extraction engine
benchmarks/
  extraction/           Reproducible generated fixtures
assets/
  readme/               README branding and diagrams
scripts/
  release/              Version and release automation
```

## Benchmarks

Synoptix publishes only reproducible benchmark measurements. The latest generated fixtures report:

| Fixture | Verified result |
| --- | --- |
| OCR image | Exact text match: `SYNOPTIX OCR 4821` |
| Native PDF | Text match and `digital` page source |
| Chart candidate | One bar candidate, uncertain status, no fabricated series |

Run the benchmark suite:

```bash
uv sync --project services/extraction-engine --extra benchmark
uv run --project services/extraction-engine python benchmarks/extraction/run_benchmarks.py
```

Methodology: [Benchmarks README](benchmarks/extraction/README.md).

## Privacy and data handling

Documents are sent only to the engine endpoint you configure. The default endpoint is loopback (`127.0.0.1`).

The browser stores workspace preferences and corrections in local storage, not document binaries. The engine stores
uploaded source files and generated exports in the configured local data directory until explicitly deleted or expired.

Review [Settings and privacy](apps/docs/src/app/docs/user-guide/settings/page.mdx) and [SECURITY.md](SECURITY.md).

## Quality checks

```bash
pnpm install --frozen-lockfile
pnpm typecheck
pnpm lint
pnpm test
pnpm build
```

Engine checks:

```bash
uv sync --project services/extraction-engine --locked --extra dev
uv run --project services/extraction-engine --locked ruff check src tests
uv run --project services/extraction-engine --locked pytest -q
```

Live engine integration:

```bash
uv run --project services/extraction-engine --locked python scripts/check-extraction-engine.py
```

## Verify releases

Published release assets must include `SHA256SUMS.txt`. Verify before executing or installing anything:

```powershell
# Windows
Get-FileHash .\Synoptix-v0.1.0-alpha.1-windows-x86_64-setup.exe -Algorithm SHA256
```

```bash
# macOS
shasum -a 256 ./Synoptix-v0.1.0-alpha.1-macos-arm64.dmg

# Linux
sha256sum -c SHA256SUMS.txt
```

Desktop/mobile signing and installer artifacts will be documented only after real builds produce verified assets.

# Stay Tuned

Improved OCR quality, table reconstruction, chart calibration, native platform integration and verified benchmark coverage are on the roadmap.

<p align="center">
  <a href="https://github.com/DevX-Crafts/Synoptix">
    <img src="https://img.shields.io/badge/Star-Synoptix-4f79df?style=for-the-badge&logo=github" alt="Star Synoptix on GitHub">
  </a>
</p>

# All Thanks To Our Contributors

<a href="https://github.com/DevX-Crafts/Synoptix/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=DevX-Crafts/Synoptix" alt="Synoptix contributors">
</a>

# Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md), follow [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and use the repository issue and pull request templates.

# License

This repository is licensed under the [Apache License 2.0](LICENSE).

# Acknowledgments

- [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) — local OCR engine.
- [PyMuPDF](https://github.com/pymupdf/PyMuPDF) — PDF parsing and page rendering.
- [pdfplumber](https://github.com/jsvine/pdfplumber) — PDF text and geometry extraction.
- [OpenCV](https://github.com/opencv/opencv) — image preprocessing and conservative chart-region detection.
- [FastAPI](https://github.com/fastapi/fastapi) — local extraction API.
- [Next.js](https://github.com/vercel/next.js) — web workspace and documentation framework.
- [Tauri](https://github.com/tauri-apps/tauri) — future desktop packaging shell.
