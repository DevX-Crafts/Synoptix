# Changelog

All notable user-visible changes to Synoptix should be documented in this file.

The format is based on Keep a Changelog, and versioning follows Semantic Versioning.
Release notes must only describe verified changes and verified limitations.

## [Unreleased]

### Added
- Release automation scaffolding: version manifest/scripts, release workflows, release docs, and download/release documentation pages.

### Changed
- Versioned project metadata to `0.1.0-alpha.1` as the first prerelease version candidate.

### Fixed
- N/A

### Security
- N/A

## [0.1.0-alpha.1] - 2027-01-01

### Added
- Local FastAPI extraction engine with document upload, extraction jobs, results, exports, and health/capabilities endpoints.
- Next.js web workspace for uploading documents, running extraction, reviewing results, and exporting structured output.
- Next.js documentation site with quickstart, API reference, architecture, and platform status pages.
- Shared TypeScript packages for API client/types/UI/config.
- Real extraction-engine tests/fixtures and benchmark harness under `services/extraction-engine` and `benchmarks/extraction`.
- Release/version management scripts (`version:check`, `version:set`, `release:*`) and GitHub Actions release validation workflow.

### Known Issues
- No verified desktop/mobile installer artifacts are published yet (no Tauri/Android/iOS packaging project in this repository state).
- The web app requires a reachable local Synoptix extraction engine; GitHub Pages hosts docs only.
- Chart extraction is conservative and may report uncertain/estimated values; see engine limitations.
- Release signing/notarization credentials are not configured in the repository and must be provided via GitHub secrets when platform builds are added.
