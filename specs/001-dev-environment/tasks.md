# 001: Dev environment and app scaffold: Tasks

Each task is one PR into `dev` on branch `feat/001-<task-slug>`. Tick a task only when its listed tests or checks pass, and note the evidence.

**Parallel tracks:** after T1, the backend track (T2–T6) and the frontend track (T7–T10) can run in separate worktrees. T8's generated types need T2 merged first; until then the frontend stubs against a hand-written fixture of the OpenAPI schema. T11 onwards are sequential.

## Track 0: repo hygiene

- [x] **T1: Repo hygiene and env templates.** Add `.gitattributes` (LF for `*.sh`, `Dockerfile`, `*.py`, `*.ts`, `*.tsx`), `.editorconfig`, root `.env.example`, and `.gitignore` entries for `.env`, `.venv/`, `node_modules/`, `.next/`, `playwright-report/`, `test-results/`. _ACs: NFR-1, NFR-2._ _Check: `git check-attr eol ci/scripts/x.sh` → `lf`._
  _Evidence (15 Nov): `git check-attr eol ci/scripts/x.sh` → `eol: lf`; `git check-ignore .env` → ignored, `.env.example` tracked. `.gitattributes` uses `* text=auto eol=lf` (CRLF kept for `*.ps1/.bat/.cmd`, binaries marked)._

## Track A: backend

- [x] **T2: Backend project, settings, app factory and `/health`.** `uv init`, the dependencies from design §3.7, `Settings` + `get_settings`, `create_app()`, `GET /health`, and schemas `HealthOut` and `ErrorOut`. _ACs: AC-1, AC-2, AC-4, AC-8._ _Tests: `test_health_returns_ok_without_database`, `test_settings_rejects_missing_database_url`, `test_openapi_routes_declare_summary_and_response_model`._
  _Evidence (15 Nov): gate `ruff format && ruff check && mypy --strict src tests && pytest` → 7 passed. `uvicorn --factory app.main:create_app` serves `GET /health` → `200 {"status":"ok"}`; startup without `DATABASE_URL` exits 1 with `Field required`. Deviations recorded in design §3.6 and §7 (factory entrypoint; OpenAPI-based AC-8 test)._
- [x] **T3: Errors and structured logging.** `DomainError` hierarchy + handler, `RequestValidationError` handler, structlog config, `RequestContextMiddleware`. _ACs: AC-5, AC-6._ _Tests: `test_request_id_is_echoed_when_provided`, `test_request_id_is_generated_when_absent`, `test_validation_error_uses_error_shape`._
  _Evidence (20 Nov): gate `ruff format --check && ruff check && mypy --strict src tests && pytest` → 26 passed (19 new: request ID echo/generate/invalid-replace, request log line keys via `capture_logs`, JSON rendering, `DomainError`/`DatabaseUnavailable` mapping via test-only routes, 422/404/500 error shape, logging reconfiguration). Deviations recorded in design §3.4 and §3.5: extra `HTTPException` and catch-all 500 handlers so every error has `{code, detail}`; ruff `N818` disabled for condition-named errors. Disabling uvicorn's access log is left to the T6 entrypoint. The OpenAPI schema still documents 422 as FastAPI's default `HTTPValidationError`; fix when a route first takes input._
- [x] **T4: Database session, readiness and Alembic.** `core/db.py`, `DbSession` alias, `ping_database` repository, `check_readiness` service with timeout, `GET /health/ready`, async Alembic env, migration `0001_enable_pgvector`. _ACs: AC-3, AC-7._ _Tests: `test_ready_returns_503_with_error_shape_when_database_unreachable` (unit). Also make the `client` fixture override `get_db_session` with a dependency that fails if used, so `test_health_returns_ok_without_database` proves AC-2 (design §7)._
  _Evidence (20 Nov): gate `ruff format --check && ruff check && mypy --strict src tests && pytest` → 34 passed (8 new: 503 error shape for `OSError` and `OperationalError` with no DSN/password in the body, 503 on timeout in <2 s, fake-session 200 `ready`, OpenAPI 503 → `ErrorOut` `$ref`, per-app engine, lifespan without a DB); `mypy --strict migrations` clean. The `app` fixture overrides `get_db_session` with a dependency that fails the test if used (checked with a throwaway probe test that failed as expected). `alembic upgrade head --sql` renders `CREATE EXTENSION IF NOT EXISTS vector` and revision `0001`; `alembic upgrade head` without `DATABASE_URL` fails fast with `Field required`. Live `uvicorn --factory` with no database: `/health` → 200, `/health/ready` → `503 {"code":"database_unavailable","detail":"Database did not answer within 2.0s"}`. The Docker upgrade/downgrade smoke test was not run (Docker Desktop not running); T5's testcontainers tests cover it. Deviations recorded in design §3.2, §3.3 and §3.6 (engine per app on `app.state`; programmatic `sqlalchemy.url` override in `env.py`)._
- [x] **T5: Backend integration tests.** A testcontainers fixture (session-scoped pgvector container, migrated) and the `integration` marker. _ACs: AC-3, AC-7, AC-17._ _Tests: `test_ready_returns_ready_when_database_reachable`, `test_migrations_upgrade_and_downgrade_cleanly`, `test_vector_extension_enabled_after_upgrade`._
  _Evidence (21 Nov), Windows + Docker Desktop 28.4: gate `ruff format --check && ruff check && mypy --strict src tests && pytest` → 37 passed, 0 skipped (3 new integration tests run against `pgvector/pgvector:pg16`); full run ~8–11 s warm (container start ~8 s), ~41 s on the first run with image pulls. `pytest -m "not integration"` → 34 passed, 3 deselected in <1 s, and `docker events` shows no container created. With Docker unreachable (`DOCKER_HOST=tcp://127.0.0.1:1`) the 3 integration tests error with the "Integration tests need Docker…" message and the run exits non-zero (no skips). `docker ps -a` after each run shows no leftover test or Ryuk containers. This closes T4's unverified Alembic upgrade/downgrade gap (AC-7): on a clean database `upgrade head` → `downgrade base` → `upgrade head` all succeed with the expected revision after each step, and `vector` is in `pg_extension` after upgrade and gone after downgrade. Decisions recorded in design §8 (plain `pytest` runs integration and fails loudly without Docker; migration tests use a per-test database in the shared container; `types-docker` dev dependency)._
- [ ] **T6: Backend Dockerfile and gate script.** Multi-stage non-root image, `docker-entrypoint.sh` (with `RUN_MIGRATIONS` switch), `.dockerignore`, `ci/scripts/backend-check.sh`. _ACs: AC-14, AC-15, AC-16._ _Check: `bash ci/scripts/backend-check.sh` exits 0; image builds; `docker run ... id -u` ≠ 0._

## Track B: frontend

- [x] **T7: Frontend scaffold and config.** `create-next-app@15` (TS, App Router, Tailwind, ESLint), pnpm `packageManager` pin, feature-folder layout, `@/` aliases, Prettier, `lib/config.ts`, Vitest + RTL + MSW setup. _ACs: AC-9, AC-10._ _Tests: `config throws listing missing API_BASE_URL`._
  _Evidence (15 Nov), in `node:24-slim`: `pnpm lint && pnpm tsc --noEmit && pnpm test` → 3 passed; `next build` succeeds without env; `node server.js` without `API_BASE_URL` → exit 1 with `ConfigError ... API_BASE_URL`; with it set → page served. Versions: Next 15.5.29, React 19.1, Tailwind 4, Zod 4, Vitest 5, MSW 3 (`onUnhandledFrame`), jsdom 31. These need **Node ≥22.12**, so local dev must use Node 24 (`.nvmrc`), as NFR-2 says. Deviations recorded in design §4.1 and §5._
  _Review follow-up (20 Nov, `chore/001-review-fixes`): `@types/node` bumped to `^24` to match the runtime; `typescript-eslint` `strict` preset added per design §4.4. On Windows with Node 24.22: `pnpm lint && pnpm tsc --noEmit && pnpm test` → 3 passed, `pnpm format:check` clean, and `tsc` passes with no `next-env.d.ts` or `.next/` present (fresh-clone case)._
- [x] **T8: API client and type generation.** `openapi-typescript` + `openapi-fetch`, `gen:api` script, `lib/api/client.ts` with `ApiError` parsing `{code, detail}`, and a committed `schema.d.ts` generated from T2/T4. _ACs: AC-12._ _Tests: `parses backend error shape into ApiError`._
  _Evidence (20 Nov), on Windows with Node 24.22: `pnpm gen:api` against the local backend (`uvicorn --factory app.main:create_app`) wrote `lib/api/schema.d.ts` (`/health`, `HealthOut`); `pnpm format:check && pnpm lint && pnpm tsc --noEmit && pnpm test` → 6 passed (`parses backend error shape into ApiError`, the `unknown_error` fallback, typed 200 data). Versions: `openapi-fetch` 0.17.0, `openapi-typescript` 7.13.0. Deviation (design §4.2): `gen:api` runs `scripts/gen-api.mjs` because `${API_BASE_URL:-...}` does not work in `cmd.exe`. **`schema.d.ts` must be regenerated after T4 merges** (adds `/ready` and `ErrorOut`); then tie the Zod error schema in `client.ts` to `components["schemas"]["ErrorOut"]`._
  _Follow-up done (21 Nov, `feat/001-system-status`): `pnpm gen:api` against the T4 backend regenerated `schema.d.ts` (adds `/health/ready`, `ReadinessOut`, `ErrorOut`, 503 → `ErrorOut`); `errorBodySchema` now `satisfies z.ZodType<components["schemas"]["ErrorOut"]>` and the TODO is gone._
- [x] **T9: System status feature and landing page.** `fetchApiReadiness`, `ApiStatusBadge` (cva variants), `app/page.tsx` (force-dynamic), `loading.tsx`, `error.tsx`. _ACs: AC-11, AC-18._ _Tests: `shows API ready`, `shows API unavailable`, `returns ready on 200`, `returns unavailable on 503`, `returns unavailable on network error`._
  _Evidence (21 Nov), on Windows with Node 24.22: `pnpm format:check && pnpm lint && pnpm tsc --noEmit && pnpm test` → 14 passed (8 new: the five named tests, plus unavailable on a 502 HTML body, `returns unavailable when the request times out` (real abort path with `AbortSignal.timeout` shortened to 20 ms via `vi.spyOn`, no 3 s wait), and `error.tsx` "Try again" calls `reset`). The readiness tests run in `@vitest-environment node` so Node's own `fetch`/`DOMException` are used, as on the Next server. `pnpm build` in `node:24-slim` without env → `/` is `ƒ` (dynamic). Smoke test of `node .next/standalone/server.js` (in that container, `API_BASE_URL=http://host.docker.internal:8000`) against `uvicorn --factory`: no DB → page shows `API: unavailable` and the server logs `API readiness check failed: ... 503 (database_unavailable)`; throwaway `pgvector/pgvector:pg16` → `API: ready`. On the Windows host, `pnpm build` compiles but the standalone trace step fails with `EPERM: symlink` (pnpm symlinks need Developer Mode); build in Docker (T10) instead. Deviations recorded in design §4.3 (non-network exceptions rethrown to `error.tsx`; shared `components/ui/page-shell.tsx`)._
- [ ] **T10: Frontend Dockerfile and gate script.** Standalone multi-stage non-root image, `.dockerignore`, `ci/scripts/frontend-check.sh`. _ACs: AC-15, AC-18._ _Check: `bash ci/scripts/frontend-check.sh` exits 0 (it includes `pnpm format:check`, design §6); image builds; `id -u` ≠ 0._

## Track C: integration (sequential)

- [ ] **T11: Docker compose stack.** `docker-compose.yml` with `db`, `api` and `web`, healthchecks, `depends_on: service_healthy`, the `pgdata` volume and `.env` wiring. _ACs: AC-13, AC-14._ _Check: `docker compose up -d --build --wait` succeeds cold in under 3 minutes; the page shows "API: ready"; data survives `down` and `up` (without `-v`)._
- [ ] **T12: Playwright smoke test and e2e script.** `playwright.config.ts` (baseURL `http://localhost:3000`, Chromium only), `e2e/smoke.spec.ts`, `test:e2e` script, `ci/scripts/e2e.sh` with a teardown trap. _ACs: AC-19._ _Tests: `landing page shows API ready`._
- [ ] **T13: pre-commit hooks.** `.pre-commit-config.yaml` as in design §6, including `forbid-source-documents`. _ACs: AC-20._ _Check: `pre-commit run --all-files` passes; committing a dummy `data/x.pdf` is rejected (record in sprint log)._
- [ ] **T14: Docs and command reference.** README **Quickstart** (prerequisites with versions, `docker compose up -d --wait`, the three `ci/scripts`, `pnpm gen:api`); fill in CLAUDE.md §13 Commands; log notable AI usage in `docs/ai-workflow.md`. Document host-run env: root `.env` uses compose hostnames (`db`, `api`), but `uv run` reads `backend/.env` and `pnpm dev` reads `frontend/.env.local`, so give `localhost` values for those (or per-app `.env.example` files). _ACs: AC-21._
- [ ] **T15: Cross-platform verification.** Run every Quickstart command on Windows (Git Bash + Docker Desktop) and inside a clean Linux container (`docker run --rm -v ...:/repo` with uv, Node and pnpm), and record the evidence in `sprints/sprint-0.md`. Tick every AC in `requirements.md` with its evidence. _ACs: AC-22, all._

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1, AC-2, AC-4, AC-8 | T2 |
| AC-3 | T4, T5 |
| AC-5, AC-6 | T3 |
| AC-7 | T4, T5 |
| AC-9, AC-10 | T7 |
| AC-11 | T9 |
| AC-12 | T8 |
| AC-13 | T11 |
| AC-14 | T6, T11 |
| AC-15 | T6, T10 |
| AC-16 | T6 |
| AC-17 | T5 |
| AC-18 | T9, T10 |
| AC-19 | T12 |
| AC-20 | T13 |
| AC-21 | T14 |
| AC-22 | T15 |
| NFR-1, NFR-2 | T1 (and every task) |
| NFR-3 | T6, T10, T12 |
