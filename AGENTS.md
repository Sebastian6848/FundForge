# Repository Guidelines

## Project Structure

- `apps/api/main.py` creates the Flask app. Place HTTP adapters in `apps/api/routes/` and keep Flask out of `src/fundforge/`.
- `apps/worker/` consumes jobs from `src/fundforge/jobs/`. Keep long refresh work out of HTTP reads.
- `src/fundforge/` holds the Python SDK, application use cases and business modules. Use `data/providers/` for upstream clients, `infrastructure/database/models/` for tables and `infrastructure/database/migrations/versions/` for schema changes.
- `services/data-bridge/src/` holds Express routes, providers and services. Keep third-party response parsing inside providers.
- `apps/web/src/` holds the Vue dashboard. Put routing and workspace state in `app/`, pages and API methods in `features/<domain>/`, and cross-feature HTTP configuration in `shared/api/`.
- `docs/` holds architecture notes and example data. Screenshots live in `docs/images/`.

## Local Development and Builds

Use Python 3.11+ and Node.js 18+. From the root, copy missing configuration from `.env.example` and `services/data-bridge/.env.example` to the adjacent `.env` files. Keep API keys and runtime files in `storage/` out of Git. Use paths from `src/fundforge/core/settings.py` for the database, caches and backups.

Run `uv sync --frozen`, `npm --prefix apps/web ci` and `npm --prefix services/data-bridge ci`. Start `uv run --frozen fundforge-api` (5000), `npm --prefix services/data-bridge run dev` (3100) and `npm --prefix apps/web run dev` (5173) in separate terminals. Linux and WSL users can run `./一键启动.sh`.

## Coding Style

Use four spaces and `snake_case` for Python functions and modules. Use two spaces and `camelCase` for JavaScript and TypeScript functions. Name Vue components in PascalCase, such as `FundSearch.vue`. Follow each file’s punctuation conventions. The data bridge uses semicolons and `.js` extensions for relative TypeScript imports.

## Testing

Run `uv run --frozen pytest` from the root. Use fixed dates and fund values for financial tests. Keep route contracts and response fixtures under `tests/fixtures/`. Check migrations on a copy of an existing database.

Run `npm run typecheck` and `npm run build` in both `services/data-bridge/` and `apps/web/`. For UI changes, exercise the affected workflow against both local services.

## Commits and Pull Requests

Recent commits use short Chinese summaries, sometimes prefixed with `fix：`. Name the affected feature and behavior. In pull requests, describe the change, link related issues, list checks run, and include screenshots for visible dashboard changes.
