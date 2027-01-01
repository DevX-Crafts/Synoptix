# Synoptix

**Visual Data Intelligence.** Synoptix is a local-first workspace for extracting text, tables and charts from images and PDFs, then reviewing results against source evidence before export.

> The web interface requires a reachable Synoptix extraction engine for document processing. It shows an explicit unavailable state when the engine cannot be reached; it does not provide mock or offline extraction results.

[![CI](https://github.com/DevX-Crafts/Synoptix/actions/workflows/ci.yml/badge.svg)](https://github.com/DevX-Crafts/Synoptix/actions/workflows/ci.yml)
[![Release](https://github.com/DevX-Crafts/Synoptix/actions/workflows/release.yml/badge.svg)](https://github.com/DevX-Crafts/Synoptix/actions/workflows/release.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

## Download Synoptix

Current source version: `v0.1.0-alpha.1` (alpha prerelease).  
No public desktop/mobile installer binaries are published yet because no verified desktop/mobile packaging project exists in this repository state.

| Platform | Architecture | Status | Download |
|---|---|---|---|
| Windows | x86_64 (ARM64 only if verified) | In development | [Releases page](https://github.com/DevX-Crafts/Synoptix/releases) (no verified installer yet) |
| macOS | Apple Silicon / Intel (if verified) | In development | [Releases page](https://github.com/DevX-Crafts/Synoptix/releases) (no verified installer yet) |
| Linux | x86_64 (ARM64 only if verified) | In development | [Releases page](https://github.com/DevX-Crafts/Synoptix/releases) (no verified installer yet) |
| Android | Supported devices (when implemented) | In development | [Releases page](https://github.com/DevX-Crafts/Synoptix/releases) (no verified APK/AAB yet) |
| iOS | Supported devices (when implemented) | In development | [Releases page](https://github.com/DevX-Crafts/Synoptix/releases) (no verified TestFlight/App Store release yet) |
| Web workspace / docs | Source build | Available from source | [Quickstart](#get-started) |

- All releases/tags: https://github.com/DevX-Crafts/Synoptix/releases
- Latest stable release (when published): https://github.com/DevX-Crafts/Synoptix/releases/latest
- Current prerelease tag (when published): https://github.com/DevX-Crafts/Synoptix/releases/tag/v0.1.0-alpha.1

> Prereleases (alpha/beta/rc) are marked as GitHub prereleases. Do not use `/releases/latest` for prereleases; use the specific tag release URL.

## Workspace

- `apps/web` — Next.js workspace UI.
- `apps/docs` — Next.js and MDX documentation site.
- `packages/api-client` — typed HTTP client and wire-shape normalization.
- `packages/types` — shared TypeScript contracts.
- `packages/ui` — accessible UI primitives and design tokens.
- `packages/config` — shared TS/ESLint/tokens config.
- `services/extraction-engine` — Python extraction service.
- `packages/contracts` — cross-language API schemas.
- `scripts/release` — version/release automation.

Desktop and mobile applications are separate platform targets. See [docs/developers/platforms](apps/docs/src/app/docs/developers/platforms/page.mdx) for current integration boundaries; packaging is not claimed until real platform builds and artifacts exist.

## Requirements

- Node.js 22+
- pnpm 11+
- Python 3.11+ and `uv` for the extraction engine
- Tesseract OCR (local binary) for OCR features (`tesseract --version`)

## Get started

```sh
pnpm install
pnpm dev
```

In a second terminal, set up and start the extraction engine:

```sh
uv sync --project services/extraction-engine
uv run --project services/extraction-engine uvicorn synoptix_engine.api:app --host 127.0.0.1 --port 8000
```

The web app defaults to `http://127.0.0.1:8000`; configure `NEXT_PUBLIC_SYNOPTIX_ENGINE_URL` to use another endpoint.

Start the documentation site with `pnpm dev:docs` (port 3001).

## Quality checks

```sh
pnpm typecheck
pnpm lint
pnpm test
pnpm build
```

Engine checks:

```sh
uv run --project services/extraction-engine --extra dev ruff check src tests
uv run --project services/extraction-engine --extra dev pytest -q
```

## Versioning and releases

Version source of truth: `scripts/release/version.json`.

```powershell
pnpm version:check
pnpm version:set 0.1.0-alpha.1
pnpm release:check
pnpm release:prepare -- 0.1.0-alpha.1
pnpm release:tag -- 0.1.0-alpha.1
```

See [docs/versioning.md](docs/versioning.md) and [docs/releasing.md](docs/releasing.md).

## Verify release checksums

When release assets are published, download `SHA256SUMS.txt` from the same GitHub Release and verify:

```powershell
# Windows PowerShell
Get-FileHash .\Synoptix-vX.Y.Z-windows-x86_64-setup.exe -Algorithm SHA256
```

```sh
# macOS
shasum -a 256 ./Synoptix-vX.Y.Z-macos-arm64.dmg
```

```sh
# Linux
sha256sum -c SHA256SUMS.txt
```

## Privacy

The browser sends documents only to the configured engine endpoint. The web app does not require an account or hosted extraction service. Workspace preferences, recent-document metadata, history and correction metadata are stored in browser local storage; document bytes are not stored there. Review the [security policy](SECURITY.md) and [privacy guide](apps/docs/src/app/docs/user-guide/settings/page.mdx).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md), the [Code of Conduct](CODE_OF_CONDUCT.md), and the issue and pull request templates under `.github/`.

## License

Apache-2.0. See [LICENSE](LICENSE).
