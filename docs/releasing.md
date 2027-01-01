# Releasing Synoptix

Synoptix releases are managed with SemVer and the scripts under `scripts/release/`.

`scripts/release/version.json` is the release manifest. The workspace package manifests, Python package, Python engine version and documentation release metadata must match it.

```sh
pnpm version:check
pnpm release:check
```

Set a prerelease or stable version:

```sh
pnpm version:set 0.1.0-alpha.2
```

Prepare release notes and the changelog:

```sh
pnpm release:prepare -- 0.1.0-alpha.2
```

Only create a local annotated tag after validation passes:

```sh
pnpm release:tag -- 0.1.0-alpha.2
```

Pushing a tag is explicit and triggers `.github/workflows/release.yml`:

```sh
git push origin main
git push origin v0.1.0-alpha.2
```

The release workflow creates a draft GitHub Release. Assets and checksums must be reviewed before publication.
