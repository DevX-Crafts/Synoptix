# Releasing Synoptix

This document describes the manual + automated release process.

## Prerequisites

- GitHub repo access to `DevX-Crafts/Synoptix`
- Node.js 22+, pnpm 11+
- Python/uv for engine checks
- Clean working tree on the intended release branch
- No existing local/remote tag for the target version

Optional:
- GitHub CLI (`gh`) authenticated: `gh auth status`

## Recommended first release

`v0.1.0-alpha.1` (alpha prerelease). Mark as GitHub prerelease.

## 1) Prepare

```powershell
git checkout main
git pull --ff-only
pnpm install --frozen-lockfile
pnpm version:set 0.1.0-alpha.1
pnpm version:check
pnpm typecheck
pnpm lint
pnpm test
pnpm build
```

Engine checks:

```powershell
uv sync --project services/extraction-engine --extra dev
uv run --project services/extraction-engine --extra dev ruff check src tests
uv run --project services/extraction-engine --extra dev pytest -q
uv build --project services/extraction-engine
```

Update `CHANGELOG.md` with verified changes only.

## 2) Commit

```powershell
git status
git add -A
git commit -m "chore(release): v0.1.0-alpha.1"
```

## 3) Create annotated tag (local)

```powershell
pnpm release:check
pnpm release:tag -- 0.1.0-alpha.1
```

Or manually:

```powershell
git tag -a v0.1.0-alpha.1 -m "Synoptix v0.1.0-alpha.1"
```

## 4) Push (requires explicit approval)

```powershell
git push origin main
git push origin v0.1.0-alpha.1
```

Pushing `v*` triggers `.github/workflows/release.yml`.

## 5) GitHub Actions release workflow

The workflow:
- validates tag format and version consistency
- runs JS tests/build and Python engine checks
- builds Python sdist/wheel artifacts
- generates SHA256SUMS
- creates or updates a **published** GitHub Release and uploads real assets
- marks alpha/beta/rc as prerelease

It does **not** create fake desktop/mobile installers. Desktop/mobile jobs must only be enabled when real platform projects/builds exist.

## Manual workflow dispatch

Use **Actions → Release → Run workflow**:

- Set `dry_run=true` to build and validate only.
- Set `dry_run=false` to build, create/update and publish the GitHub Release.
- Supply `tag` when rebuilding a specific existing tag. Leave it empty to use `scripts/release/version.json`.

Tag pushes publish a release after validation, tests, engine packaging and checksum generation succeed. A workflow run
that failed before its publish job creates no release; a tag by itself is not a published release.

## 6) Publish an existing draft release

After reviewing assets/checksums/notes in GitHub UI:

```powershell
gh auth status
gh release view v0.1.0-alpha.1 --repo DevX-Crafts/Synoptix
# publish draft after reviewing its assets:
gh release edit v0.1.0-alpha.1 --repo DevX-Crafts/Synoptix --draft=false
```

## Manual gh release (only if CI is not used)

```powershell
gh release create v0.1.0-alpha.1 `
  --repo DevX-Crafts/Synoptix `
  --title "Synoptix v0.1.0-alpha.1" `
  --notes-file RELEASE_NOTES.md `
  --prerelease `
  path\to\real\assets\*
```

Upload checksums too. Never publish a release with missing/failed required artifacts.

## Required GitHub settings

- Actions enabled
- Workflow permissions: allow Actions to create releases only via `contents: write` in release job (already scoped in workflow)
- Protect `main` (recommended)
- Protect tags/release branches as desired
- Do not allow force-push/tag deletion for published releases

## Required secrets (only for platforms you actually build)

Windows signing (optional until available):
- `WINDOWS_CERT_PFX_BASE64`
- `WINDOWS_CERT_PASSWORD`
- `WINDOWS_SIGN_TIMESTAMP_URL`

macOS signing/notarization (optional):
- `APPLE_CERTIFICATE_P12_BASE64`
- `APPLE_CERTIFICATE_PASSWORD`
- `APPLE_ID`
- `APPLE_APP_SPECIFIC_PASSWORD`
- `APPLE_TEAM_ID`

Android signing (optional):
- `ANDROID_KEYSTORE_BASE64`
- `ANDROID_KEYSTORE_PASSWORD`
- `ANDROID_KEY_ALIAS`
- `ANDROID_KEY_PASSWORD`

iOS (optional):
- Apple signing cert/profile secrets or App Store Connect API key secrets (use GitHub Actions secrets only)

Never commit secrets. Never print secret values in logs.

## Safety rules

- No force-push.
- No tag deletion/reuse.
- No publishing from dirty working tree.
- No fake artifacts/links.
- No stable release for alpha/beta/rc tags.
