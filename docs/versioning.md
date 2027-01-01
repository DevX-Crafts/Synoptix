# Synoptix versioning

Synoptix uses SemVer with supported prerelease channels:

- `MAJOR.MINOR.PATCH`
- `MAJOR.MINOR.PATCH-alpha.N`
- `MAJOR.MINOR.PATCH-beta.N`
- `MAJOR.MINOR.PATCH-rc.N`

The current prepared version is `0.1.0-alpha.1`, represented by tag `v0.1.0-alpha.1`.

Run `pnpm version:check` after changing versions. The check verifies workspace package manifests, engine package metadata, the release manifest and documentation release metadata.

Do not claim an installed or downloadable platform until a real build, checksum and GitHub Release asset exist.
