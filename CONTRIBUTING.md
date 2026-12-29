# Contributing to Synoptix

Thank you for helping improve Synoptix. Contributions should preserve the project's local-first privacy boundary and produce real, verifiable behavior.

## Before you start

1. Check existing issues and pull requests for related work.
2. For substantial changes, open an issue to agree on scope and interfaces.
3. Do not include credentials, private documents, OCR model binaries, generated extraction output, or personal data.

## Development setup

Use Node.js 22 or later and pnpm 11 or later. Install dependencies with `pnpm install`, start the web UI with `pnpm dev`, and start the engine separately according to its README. The documentation site runs with `pnpm dev:docs`.

## Change guidelines

- Keep changes focused and follow existing package boundaries.
- Do not add fake extraction results, demo API responses, or controls that do not work.
- Report engine unavailability and input validation errors explicitly.
- Keep API contracts aligned between `packages/types`, `packages/api-client`, the engine and schemas.
- Do not persist document bytes in browser local storage.
- Add focused tests for behavior you change and update relevant docs.

## Before submitting

Run the checks relevant to your change:

```sh
pnpm typecheck
pnpm lint
pnpm test
pnpm build
```

For Python or native platform changes, also run the checks specified by that component. Include commands and results in your pull request description, and call out checks that could not run.

## Pull requests

Use the pull request template. Explain the user impact, privacy implications, tests, and any platform or engine prerequisites. Keep the diff reviewable and do not bundle unrelated formatting or generated artifacts.
