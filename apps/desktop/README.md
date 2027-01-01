# Synoptix Desktop (Tauri 2)

This is the desktop shell for Synoptix. It hosts the existing Next.js workspace UI and manages a **local** extraction engine process.

## What it does

- Starts/stops a bundled local Python extraction engine on loopback.
- Exposes desktop commands for engine status, native export save path, local settings persistence, and OCR model checksum verification/consent.
- Never sends documents to cloud services; the UI talks to the configured local engine.

## Build prerequisites

- Node.js 22+ and pnpm
- Rust toolchain (stable) + platform Tauri prerequisites
- A bundled engine runtime placed under `apps/desktop/src-tauri/resources/engine/` (built by release packaging scripts)

## Development

From repo root:

```sh
pnpm install
pnpm --filter @synoptix/desktop dev
```

For a static production-like frontend bundle:

```sh
set SYNOPTIX_STATIC_EXPORT=1
pnpm --filter @synoptix/web build
```

## Packaging notes

- Installers/bundles are produced only by verified CI/release workflows with required signing credentials.
- OCR models are not auto-downloaded silently; model acceptance requires explicit user action and SHA-256 verification.
