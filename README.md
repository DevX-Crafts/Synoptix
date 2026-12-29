# Synoptix

**Visual Data Intelligence.** Synoptix is a local-first workspace for extracting text, tables and charts from images and PDFs, then reviewing results against source evidence before export.

> The web interface requires a reachable Synoptix extraction engine for document processing. It shows an explicit unavailable state when the engine cannot be reached; it does not provide mock or offline extraction results.

## Workspace

- `apps/web` — Next.js workspace UI.
- `apps/docs` — Next.js and MDX documentation site.
- `packages/api-client` — typed HTTP client and wire-shape normalization.
- `packages/types` — shared TypeScript contracts.
- `packages/ui` — accessible UI primitives and design tokens.
- `services/extraction-engine` — Python extraction service.
- `packages/contracts` — cross-language API schemas.

Desktop and mobile applications are separate platform targets. See the [platform guide](apps/docs/src/app/docs/developers/platforms/page.mdx) for current integration boundaries; packaging is not claimed until real platform builds and artifacts exist.

## Requirements

- Node.js 22+
- pnpm 11+
- Python and `uv` for the extraction engine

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

To check a completed release directory, run `pnpm checksums -- <path>` or `node scripts/checksums.mjs <path>`. Generate notes between refs with `pnpm release:notes -- <previous-tag> [target-ref]`.

## Privacy

The browser sends documents only to the configured engine endpoint. The web app does not require an account or hosted extraction service. Workspace preferences, recent-document metadata, history and correction metadata are stored in browser local storage; document bytes are not stored there. Review the [security policy](SECURITY.md) and [privacy guide](apps/docs/src/app/docs/user-guide/settings/page.mdx).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md), the [Code of Conduct](CODE_OF_CONDUCT.md), and the issue and pull request templates under `.github/`.

## License

Apache-2.0. See [LICENSE](LICENSE).
