# Installation

This folder documents installation paths for Synoptix.

## Current supported path (verified)

Build and run from source:

- Web workspace: `apps/web` (Next.js)
- Extraction engine: `services/extraction-engine` (Python/FastAPI)
- Docs: `apps/docs` (Next.js static export)

See the root [README](../../README.md) and [docs/quickstart](../../apps/docs/src/app/docs/quickstart/page.mdx).

## Binary installers

No verified desktop/mobile installer artifacts are published in this repository state.

When published, official downloads will be attached to GitHub Releases:
https://github.com/DevX-Crafts/Synoptix/releases

Rules:
- Only download assets from official GitHub Releases.
- Verify SHA-256 checksums from `SHA256SUMS.txt`.
- Alpha/beta/rc releases are prereleases; use the specific tag URL.
- Unsigned builds must be labeled unsigned; do not claim notarization/signing.

## Platform status

| Platform | Status | Notes |
|---|---|---|
| Windows (x86_64) | In development | No verified Tauri desktop packaging/artifacts. |
| macOS (ARM64/x86_64) | In development | No verified Tauri packaging/signing/notarization. |
| Linux (x86_64) | In development | No verified Tauri packaging/artifacts. |
| Android | In development | No native Android project/release pipeline. |
| iOS | In development | No native iOS project/release pipeline. |
| Web/docs | Source available | Docs can deploy statically; web requires local engine. |

## Checksum verification

Windows PowerShell:
```powershell
Get-FileHash .\Synoptix-vX.Y.Z-windows-x86_64-setup.exe -Algorithm SHA256
```

macOS:
```sh
shasum -a 256 ./Synoptix-vX.Y.Z-macos-arm64.dmg
```

Linux:
```sh
sha256sum -c SHA256SUMS.txt
```
