# Synoptix Versioning

## Semantic Versioning

Synoptix uses SemVer: `MAJOR.MINOR.PATCH`.

- **MAJOR**: breaking API/behavior changes or a major stable milestone.
- **MINOR**: backward-compatible features.
- **PATCH**: backward-compatible fixes.

Prereleases:
- `-alpha.N`: early development, incomplete features. GitHub prerelease.
- `-beta.N`: feature-complete enough for public testing. GitHub prerelease.
- `-rc.N`: release candidate. GitHub prerelease.

`v1.0.0` is reserved for a stable, tested public release with documented compatibility. A passing build alone does not justify `v1.0.0`.

## First release recommendation

Recommended first tag: **`v0.1.0-alpha.1`**.

Reason: the repository contains a real local extraction engine, web workspace, docs, tests, and benchmarks, but no verified desktop/mobile installer projects/artifacts and no published signed binaries. The core workflow is still evolving and should be treated as an alpha prerelease.

## Single source of truth

Authoritative version file: `scripts/release/version.json`.

Synchronized targets (when present):
- `package.json` (root)
- `apps/*/package.json`
- `packages/*/package.json`
- `services/extraction-engine/pyproject.toml`
- `services/extraction-engine/src/synoptix_engine/__init__.py`
- `apps/docs/src/lib/release.ts` (docs display metadata)

Do not mass-replace dependency versions. The scripts only touch known Synoptix version fields.

## Commands

```powershell
pnpm version:check
pnpm version:set 0.1.0-alpha.1
```

`version:set` updates known Synoptix version fields and the release manifest. `version:check` fails if any known target is out of sync.

## Tag rules

- Tag format: `vMAJOR.MINOR.PATCH` or `vMAJOR.MINOR.PATCH-(alpha|beta|rc).N`
- Never overwrite an existing published tag/release.
- Never publish stable from a prerelease tag.
- Pushing a valid tag triggers `.github/workflows/release.yml`.
