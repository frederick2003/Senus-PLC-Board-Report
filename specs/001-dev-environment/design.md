# 001: Dev environment and app scaffold: Design

| | |
| --- | --- |
| **Status** | Approved, 15 Nov 2026 |
| **Requirements** | [requirements.md](requirements.md) |

## 1. Overview

```mermaid
flowchart LR
  browser[Browser :3000] --> web[web: Next.js 15<br/>standalone server]
  web -- "server-side fetch<br/>API_BASE_URL=http://api:8000" --> api[api: FastAPI / uvicorn :8000]
  api -- asyncpg --> db[(db: Postgres 16 + pgvector<br/>volume pgdata)]
  playwright[Playwright on host] --> browser
  pytest[pytest + testcontainers] -. own throwaway Postgres .-> tdb[(pgvector container)]
```

The browser never calls the API directly in this spec. All reads happen in Server Components (`frontend/CLAUDE.md` §2), so no CORS configuration is needed yet.

## 2. Repository additions

```
.gitattributes            *.sh, Dockerfile, *.py → eol=lf (Windows host, Linux containers)
.editorconfig
.env.example              root: compose-level variables
.pre-commit-config.yaml
docker-compose.yml
ci/scripts/
  backend-check.sh        AC-16 gate
  frontend-check.sh       AC-18 gate
  e2e.sh                  compose up --wait → playwright → compose down
backend/
  pyproject.toml  uv.lock  Dockerfile  .dockerignore  alembic.ini
  docker-entrypoint.sh    alembic upgrade head && exec uvicorn ...
  migrations/
    env.py                async engine from Settings
    versions/0001_enable_pgvector.py
  src/app/
    main.py               create_app() factory (no module-level app; run with uvicorn --factory)
    api/routes/health.py
    api/router.py
    core/config.py        Settings, get_settings
    core/deps.py          DbSession alias
    core/db.py            engine + session factory
    core/exceptions.py    DomainError, DatabaseUnavailable, handler
    core/logging.py       structlog config
    core/middleware.py    RequestContextMiddleware
    repositories/health_repository.py
    services/health_service.py
    schemas/health.py
  tests/
    conftest.py           app/client fixtures, postgres container fixture
    api/routes/test_health.py
    integration/test_readiness_db.py
    migrations/test_migrations.py
frontend/
  package.json  pnpm-lock.yaml  next.config.ts  Dockerfile  .dockerignore
  vitest.config.ts  playwright.config.ts
  app/layout.tsx  app/page.tsx  app/loading.tsx  app/error.tsx
  features/system-status/
    api/fetch-api-readiness.ts
    components/api-status-badge.tsx
    types.ts
  lib/config.ts
  lib/api/client.ts       openapi-fetch client + ApiError
  lib/api/schema.d.ts     generated (never hand-edited)
  tests/msw/server.ts  tests/msw/handlers.ts  tests/setup.ts
  e2e/smoke.spec.ts
```

## 3. Backend design

### 3.1 Settings (AC-4)

| Variable | Type | Required | Example / default |
| --- | --- | --- | --- |
| `APP_ENV` | `Literal["local","test","prod"]` | yes | `local` |
| `DATABASE_URL` | `PostgresDsn` (asyncpg scheme) | yes | `postgresql+asyncpg://senus:senus@db:5432/senus` |
| `LOG_LEVEL` | `Literal["DEBUG","INFO","WARNING","ERROR"]` | no | `INFO` |
| `LOG_JSON` | `bool` | no | `true` (`false` gives pretty console output locally) |
| `DB_READY_TIMEOUT_SECONDS` | `float` | no | `2.0` |

`load_settings()` is `lru_cache`d and called inside `create_app()` when no explicit `Settings` is passed (tests pass their own). The app keeps its settings on `app.state.settings`, and routes get them through the `get_settings(request)` dependency (`AppSettings` alias in `core/deps.py`), so a test app never sees the process environment. A missing required variable raises `ValidationError` when `create_app()` runs, so the container exits non-zero (fail fast). `DATABASE_URL` must use the `postgresql+asyncpg` scheme.

### 3.2 Endpoints (AC-2, AC-3, AC-8)

| Method | Path | 200 response | Error |
| --- | --- | --- | --- |
| GET | `/health` | `HealthOut {status: "ok"}` | none |
| GET | `/health/ready` | `ReadinessOut {status: "ready"}` | 503 `ErrorOut {code: "database_unavailable", detail}` |

Both routes set `summary=` and `response_model=`; `/health/ready` also sets `responses={503: {"model": ErrorOut}}` (`/health` has no documented error, so it declares none). `ErrorOut` is the shared error schema the frontend generates types from.

### 3.3 Readiness flow (layering per `backend/CLAUDE.md` §1)

```mermaid
sequenceDiagram
  participant R as routes/health.py
  participant S as health_service.check_readiness
  participant Repo as health_repository.ping_database
  participant DB as Postgres
  R->>S: check_readiness(session, timeout)
  S->>Repo: ping_database(session)
  Repo->>DB: SELECT 1
  alt reachable within timeout
    DB-->>Repo: 1
    S-->>R: ReadinessOut(status="ready")
  else timeout / OSError / SQLAlchemyError
    S--xR: raise DatabaseUnavailable
    Note over R: global DomainError handler → 503 {code, detail}
  end
```

`check_readiness` wraps the ping in `asyncio.timeout(settings.db_ready_timeout_seconds)` so a hung database cannot stall the probe. The 503 test (AC-17) overrides `get_db_session` with a session whose `execute` raises, with no patching.

The 503 `detail` names only the failure (`Database did not answer within 2.0s`, `Database is unreachable (OperationalError)`), never the driver message, because asyncpg and SQLAlchemy messages can include the host, user or DSN. The full failure type is logged as `database_unready`. On Windows, a refused connection to `localhost` takes about 2 s (the OS retries), so locally a stopped database often surfaces as the timeout detail rather than the error one.

### 3.4 Errors (AC-5)

`core/exceptions.py` defines `DomainError(status_code=400, code="domain_error")` and `DatabaseUnavailable(503, "database_unavailable")`. One `@app.exception_handler(DomainError)` handles them, and a fallback handler for `RequestValidationError` returns `422 {code: "validation_error", detail}`, so every error shares the same shape. `detail` is a one-line summary such as `query.limit: Field required`.

Added in T3 so AC-5's "every error response" also holds for framework errors: a Starlette `HTTPException` handler (unknown routes and wrong methods become `404 {code: "not_found"}` / `405 {code: "method_not_allowed"}`, code derived from the HTTP status phrase), and a catch-all `Exception` handler returning `500 {code: "internal_error", detail: "Internal server error"}` that logs the real error but never returns it. The ruff rule `N818` (Error suffix) is disabled because domain errors are named for the condition (`DatabaseUnavailable`).

### 3.5 Logging and request context (AC-6)

`RequestContextMiddleware` is pure ASGI middleware, not `BaseHTTPMiddleware`, to avoid streaming and contextvar pitfalls. For each request it:
1. reads `X-Request-ID` if present (validated as ≤128 chars, `[A-Za-z0-9-]`), otherwise generates a `uuid4().hex`;
2. binds `request_id` to structlog contextvars;
3. on response, sets the `X-Request-ID` header and logs `event="http_request"` with `path`, `method`, `status` and `duration_ms`.

If the app raises before sending a response start, the line is still logged (in a `finally`) with `status=500`. That 500 is sent by Starlette's outermost `ServerErrorMiddleware`, so it carries no `X-Request-ID` header; every other response does. `request_id` is bound with `bound_contextvars`, so it is unbound when the request ends.

structlog renders JSON when `LOG_JSON=true` (console renderer otherwise), filters by `LOG_LEVEL`, and is configured from `create_app()` with logger caching off, so repeated configuration (one app per test) and `structlog.testing.capture_logs` both work. uvicorn's access log is disabled (`--no-access-log` in the T6 entrypoint) so request lines are not duplicated.

### 3.6 Database and migrations (AC-7, AC-14)

- `core/db.py` creates one `AsyncEngine` per app (`pool_pre_ping=True`) and an `async_sessionmaker(expire_on_commit=False)`, built in `create_app()` and kept on `app.state.db_engine` / `app.state.db_sessionmaker` (changed in T4 from "per process": per-app, like settings, so each test app gets its own engine and nothing reads the environment). Creating an engine does not connect. The app's lifespan disposes of the engine on shutdown. `get_db_session(request)` yields a session per request from the app's sessionmaker.
- Alembic `env.py` builds its async engine (`NullPool`) from `Settings.database_url` via `load_settings()`. If `sqlalchemy.url` is set on the Alembic `Config` programmatically, that wins, so integration tests can migrate a throwaway container without touching the environment. `alembic.ini` holds no URL. `target_metadata = None` until the first ORM models land. Offline mode (`--sql`) is supported. Revision files are named `<rev>_<slug>.py`.
- Migration `0001_enable_pgvector` runs `CREATE EXTENSION IF NOT EXISTS vector` on upgrade and `DROP EXTENSION IF EXISTS vector` on downgrade.
- `docker-entrypoint.sh` runs `alembic upgrade head` and then `exec uvicorn --factory app.main:create_app --host 0.0.0.0 --port 8000`. A factory (not a module-level `app`) means importing `app.main` never reads the environment, so tests build the app with explicit settings. Migrate-on-start is acceptable for local use; in prod, migrations run as a one-off ECS task (CLAUDE.md §11). The entrypoint skips migration when `RUN_MIGRATIONS=false` (any other value, or unset, migrates).
- The entrypoint (implemented in T6) is POSIX `sh` with `set -eu`, because the slim image has no bash. It `exec`s uvicorn with `--no-access-log`, so uvicorn is PID 1 and gets `SIGTERM` from `docker stop` directly (graceful shutdown in ~1.6 s, exit 0). uvicorn's own startup/shutdown lines and Alembic's `INFO` lines stay plain text; only application logs are JSON.

### 3.7 Dependencies

Runtime: `fastapi`, `uvicorn[standard]`, `pydantic-settings`, `sqlalchemy[asyncio]`, `asyncpg`, `alembic`, `structlog`.
Dev: `pytest`, `pytest-asyncio`, `httpx`, `testcontainers[postgres]`, `mypy`, `ruff`, `pre-commit`.
Versions are locked in `uv.lock`, with `requires-python = ">=3.12,<3.13"`.

## 4. Frontend design

### 4.1 Config (AC-10)

`lib/config.ts` (`import 'server-only'`) parses `process.env` with Zod:

| Variable | Scope | Example |
| --- | --- | --- |
| `API_BASE_URL` | server only | `http://api:8000` in compose, `http://localhost:8000` on the host |

Config is parsed lazily by `getServerConfig()` (not at module load), so `next build` needs no runtime env. `instrumentation.ts` → `instrumentation-node.ts` validates it once at server start and calls `process.exit(1)` on failure, because Next.js only logs errors thrown from `register()` and keeps serving. There are no `NEXT_PUBLIC_` variables yet.

### 4.2 API client and generated types (AC-12)

- `pnpm gen:api` runs `openapi-typescript ${API_BASE_URL:-http://localhost:8000}/openapi.json -o lib/api/schema.d.ts`. It does this through `node scripts/gen-api.mjs`, because pnpm runs scripts through `cmd.exe` on Windows, where the shell default `${VAR:-...}` does not work.
- `lib/api/client.ts` exports `getApiClient()`, which lazily creates an `openapi-fetch` client typed by `paths` (so importing it does not read env at build time), with `cache: "no-store"` and a fresh `AbortSignal.timeout(API_REQUEST_TIMEOUT_MS = 3000)` per request (via a wrapped `fetch`). It exports `ApiError {status, code, detail}` and `toApiError(response, errorBody)`, which parses the `{code, detail}` body with Zod and falls back to `code: "unknown_error"` when the body has another shape.
- `schema.d.ts` is committed so that `tsc` passes without a running backend. CI regenerates it and fails on any diff (spec 002).

### 4.3 System status feature (AC-11)

```ts
// features/system-status/types.ts
export type ApiReadiness = "ready" | "unavailable";
```

- `fetchApiReadiness(): Promise<ApiReadiness>` returns `"ready"` on 2xx and `"unavailable"` on 503 (or any other non-2xx), a network error (`TypeError`) or a timeout (`DOMException` `TimeoutError`), logging a one-line `console.warn` with the `ApiError` code and detail or the error name. Expected failure is a value, not an exception, so the page renders the unavailable state instead of `error.tsx`. Any other exception (e.g. `ConfigError`) is rethrown, because `error.tsx` is reserved for unexpected faults.
- `ApiStatusBadge({ readiness })` is a pure presentational Server Component that renders `<p role="status">API: ready</p>` with variant styling via `cva`.
- `app/page.tsx` is an async Server Component: `const readiness = await fetchApiReadiness()`, then `<ApiStatusBadge readiness={readiness} />`. It sets `export const dynamic = "force-dynamic"` so the status is never statically cached at build time.
- `loading.tsx` shows a skeleton badge (`role="status"`, `aria-busy`, visually hidden "Checking API…"). `error.tsx` is the required client component with a reset button.
- The page, `loading.tsx` and `error.tsx` share the centred `<main>` through `components/ui/page-shell.tsx` (frontend/CLAUDE.md §10: repeated class strings become a component).

### 4.4 Build

`next.config.ts` sets `output: "standalone"` for a small runtime image. It also sets `outputFileTracingExcludes` for `typescript`: Next traces it into the standalone server because it can load a TS config, but the standalone `server.js` inlines the config at build time, so the runtime never needs it (T10). `pnpm build` runs inside `frontend/Dockerfile`, not in the gate script, because the standalone trace step needs symlinks that a Windows host without Developer Mode refuses. ESLint uses `next/core-web-vitals` and `next/typescript`, plus the `typescript-eslint` `strict` preset (`tseslint.configs.strict`), with `--max-warnings=0`. Prettier handles formatting.

## 5. Containers and compose (AC-13 to AC-15)

| Service | Image | Healthcheck | Depends on |
| --- | --- | --- | --- |
| `db` | `pgvector/pgvector:0.8.7-pg16-trixie` (pinned in T11) | `pg_isready -U $POSTGRES_USER -d $POSTGRES_DB` | none |
| `api` | `backend/Dockerfile` target `runtime` | `python -c "urllib.request.urlopen('http://localhost:8000/health')"` | `db: service_healthy` |
| `web` | `frontend/Dockerfile` target `runtime` | `node -e "fetch('http://localhost:3000').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"` | `api: service_healthy` |

- **Backend Dockerfile:** the `builder` stage runs `uv sync --frozen --no-dev --no-install-project` (dependency layer, cached), then copies the sources and runs `uv sync --frozen --no-dev` into `/app/.venv` with `UV_COMPILE_BYTECODE=1` and `UV_LINK_MODE=copy`. The `runtime` stage copies the venv, `src/`, `alembic.ini`, `migrations/` and the entrypoint, and runs as `USER app` (uid/gid 10001); the app files stay root-owned and read-only to that user. As implemented in T6:
  - Both stages are `python:3.12.16-slim-trixie`, and the builder copies the `uv` binary from `ghcr.io/astral-sh/uv:0.13.7` (rather than using the uv-python image), so the venv's interpreter symlinks resolve identically in both stages. Tags are exact (NFR-2); digests are not pinned yet (spec 002 can add them with automated bumps). Both are `ARG`s (`PYTHON_IMAGE`, `UV_IMAGE`).
  - The project is installed editable, so the venv points at `/app/src`, which the runtime copies to the same path.
  - The runtime image has no uv and no dev dependencies (`pytest`, `ruff`, `mypy`, `httpx`, `testcontainers` all fail to import). Size ~70 MB compressed (`docker images` reports ~300 MB unpacked).
  - The image has a `HEALTHCHECK` using the same `urllib` probe on `/health` as compose; compose may override it. Each probe produces one `http_request` log line.
- **Frontend Dockerfile:** `deps` (pnpm install --frozen-lockfile via corepack, with a pnpm store cache mount) → `build` → `runtime`, all on `node:24.22.3-trixie-slim` (an exact tag, Debian trixie like the backend), copying `.next/standalone` and `.next/static` root-owned, running as a dedicated system user `app` (uid/gid 10001, no home, `nologin` shell; it matches the backend, unlike the base image's `node` user with `/bin/bash` and a writable home). The image has a `HEALTHCHECK` with the probe above; `/` still returns 200 when the API is unavailable, so it tracks the web server only. Set `HOSTNAME=0.0.0.0`: the standalone server binds to `$HOSTNAME`, which Docker sets to the container ID, so without it the server is unreachable on `localhost` (healthcheck fails).
- **Compose** (implemented in T11, root `docker-compose.yml`):
  - Top-level `name: senus`, so containers are `senus-db-1`, `senus-api-1`, `senus-web-1`, the volume is `senus_pgdata` and nothing clashes with other compose projects on the host. No obsolete `version:` key.
  - **db image:** `pgvector/pgvector:0.8.7-pg16-trixie`, an exact tag (NFR-2) on Debian trixie like the app images. The named volume `pgdata` is mounted at `/var/lib/postgresql/data`. (The T5 testcontainers fixture still uses the floating `pgvector/pgvector:pg16`; aligning it is left to a later change.)
  - **Ports:** published on `127.0.0.1` only, so the local database (with its placeholder password) is never reachable from the LAN. Host ports are configurable with the design defaults: `127.0.0.1:${DB_PORT:-5432}:5432`, `127.0.0.1:${API_PORT:-8000}:8000`, `127.0.0.1:${WEB_PORT:-3000}:3000`. Change one in `.env` when the default is taken on the host (e.g. a local Postgres on 5432).
  - **Variables:** each service gets explicit `environment:` entries rather than `env_file`, so a service only sees what it needs. They are interpolated from the root `.env` (template `.env.example`, NFR-1). `POSTGRES_USER`, `POSTGRES_PASSWORD` and `POSTGRES_DB` are required with `${VAR:?...}`, so a missing `.env` fails at `docker compose config` with a message saying to run `cp .env.example .env`. The api's `DATABASE_URL` is **built in compose** from those three (`postgresql+asyncpg://user:password@db:5432/db`), so the password is set once and cannot drift; it must therefore be URL-safe (or percent-encoded). The web's `API_BASE_URL` is fixed to `http://api:8000`, since it is compose topology rather than configuration. Both are shown as comments in `.env.example`. The api's optional settings (`APP_ENV`, `LOG_LEVEL`, `LOG_JSON`, `DB_READY_TIMEOUT_SECONDS`, `RUN_MIGRATIONS`) default to the `.env.example` values when unset. Because of the required variables, every compose command, `down` included, needs the `.env`.
  - **Healthchecks:** compose overrides the image intervals. `db`: `pg_isready` every 10s. `api` and `web`: the image probes every **30s** (each api probe logs one `http_request` line, and each web probe triggers an api `/health/ready` call, so 10s was noisy) with `start_period: 60s` and `start_interval: 2s` (db: `30s`/`1s`), so a cold start is still detected within a couple of seconds (Compose ≥2.20 with Docker Engine ≥25; checked on Compose 2.40 / Engine 28.4). The web probe fetches `/`, which calls the API's `/health/ready`, but `/` returns 200 whether or not the API is ready, so web health tracks the web server only.
  - **Runtime hardening** (added in T11 after review of PR #12): all three services set `security_opt: ["no-new-privileges:true"]`, so the setuid binaries Debian slim ships (`su`, `passwd`, `mount`, …) cannot be used to regain root. `api` and `web` also set `cap_drop: [ALL]`: they run as non-root and listen above 1024, so they need no capabilities (`CapEff` is 0 in both). `db` sets `cap_drop: [ALL]` with `cap_add: [DAC_OVERRIDE, SETGID, SETUID]`, the minimum found by dropping each of `CHOWN, DAC_OVERRIDE, FOWNER, SETGID, SETUID` in turn and testing a cold start (empty volume, initdb) and a warm restart: the postgres entrypoint starts as root and needs `DAC_OVERRIDE` to read the postgres-owned data directory (else `find: '/var/lib/postgresql/data': Permission denied`), and `SETUID`/`SETGID` for gosu to switch to `postgres` (else `failed switching to 'postgres': operation not permitted`). `no-new-privileges` does not affect gosu, which uses the `setuid` syscall rather than a setuid binary. `CHOWN` is not needed because a new named volume inherits the image's `postgres`-owned data directory, so the entrypoint's `find ... -exec chown` finds nothing to change; a bind mount, or a volume owned by another user, would need it back. Without `FOWNER` the entrypoint's best-effort `chmod` of `$PGDATA` and `/var/run/postgresql` logs `Operation not permitted` twice on each start (it ignores the failure); `initdb`, running as the owner, still sets `$PGDATA` to `0700`, and both cold and warm starts are clean otherwise. **Follow-up:** `read_only: true` (with `tmpfs` for writable paths) is not set yet; the Next standalone server needs testing with it first.
  - `depends_on` with `condition: service_healthy`: api on db, web on api. `restart: unless-stopped` on all three, so a crashed service comes back but `docker compose stop` is respected. No `init: true`: the api's uvicorn and the web's `node server.js` run as PID 1 and already stop promptly on `SIGTERM` (T6, T10).
- `docker compose up -d --wait` is the documented start command, because it blocks until every service is healthy.

## 6. Quality gates and scripts (AC-16, AC-18 to AC-20, NFR-3)

All scripts start with `set -euo pipefail`, resolve the repo root from their own location (so they run from any working directory), print a `==> [script] step` header per step, and have LF line endings (enforced by `.gitattributes`).

| Script | Does |
| --- | --- |
| `ci/scripts/backend-check.sh` | `cd backend && uv sync --frozen && ruff format --check . && ruff check . && mypy --strict src tests && pytest` (tests are type-checked too, as in T2–T5; pytest includes the integration tests, so Docker must be reachable) |
| `ci/scripts/frontend-check.sh` | `cd frontend && pnpm install --frozen-lockfile && pnpm format:check && pnpm lint && pnpm tsc --noEmit && pnpm test` |
| `ci/scripts/e2e.sh` | `docker compose up -d --build --wait`, then `pnpm test:e2e` in `frontend/`, with `trap` running `docker compose down -v` |

On Windows, these run from Git Bash. Jenkins runs them as-is in Linux agents.

**e2e as implemented (T12):**
- `frontend/playwright.config.ts`: Chromium only, `testDir: "e2e"`, no `webServer` (the script owns the stack). `baseURL` is `PLAYWRIGHT_BASE_URL` if set, else `http://127.0.0.1:${WEB_PORT:-3000}`: `127.0.0.1` rather than `localhost` because compose binds IPv4 only and Windows may resolve `localhost` to `::1`, and `WEB_PORT` because the published port is configurable (§5). `forbidOnly` and `retries: 2` when `CI` is set; trace `on-first-retry`, screenshot on failure. Reporters: `list`, `html` (`playwright-report/`, `open: "never"`) and `junit` to `frontend/test-results/junit/e2e.xml` (published by spec 002); other artefacts go to `test-results/artifacts/`. All three output dirs are git-, Prettier- and ESLint-ignored, and the config is excluded from the image build context.
- `ci/scripts/e2e.sh`: copies `.env.example` to `.env` if there is none (and removes it on exit only in that case), takes `WEB_PORT` from the environment, else from `.env`, else 3000, and exports it for Playwright. Steps: `docker compose up -d --build --wait`, then from inside `frontend/` (not `pnpm --dir frontend`: under corepack the pnpm version is picked from the working directory's `package.json`, and at the repo root a different global pnpm runs and fails with `ERR_PNPM_BAD_PM_VERSION`) `pnpm install --frozen-lockfile`, `playwright install chromium` (idempotent; browsers are not in the repo), `pnpm test:e2e`. The `EXIT` trap prints `docker compose ps --all` and the last 100 log lines per service on failure, then runs `docker compose down -v --remove-orphans` and keeps the original exit code. Built images are kept, so the next run is warm. `pnpm test:e2e:install` runs `playwright install --with-deps chromium` for a fresh Linux agent (it needs root for the system libraries); the script itself installs only the browser.

**pre-commit** (`.pre-commit-config.yaml`):
- `astral-sh/ruff-pre-commit` (ruff, ruff-format) on `^backend/`;
- `gitleaks`;
- `pre-commit-hooks`: `check-added-large-files`, `end-of-file-fixer`, `check-merge-conflict`, `check-yaml`;
- a local hook on `^frontend/` text files, `ci/scripts/pre-commit-frontend.sh`. It strips the `frontend/` prefix, runs from inside `frontend/` (the corepack issue above, so not `pnpm --dir frontend`), and runs `prettier --check --ignore-unknown` on all of them and `eslint --max-warnings=0 --no-warn-ignored` on the JS/TS ones. Both always run, so one attempt reports everything. It is `require_serial`, because type-aware ESLint is slow to start and parallel batches cost more;
- a local `fail`-language hook, `forbid-source-documents`, that matches `(?i)(^data/|\.(pdf|docx)$)`. It is listed first.

Hook revisions are pinned; the ruff rev matches the ruff version in `backend/uv.lock`, so the hook and `backend-check.sh` agree. pre-commit itself is a backend dev dependency: install with `cd backend && uv run pre-commit install`, and run everything with `uv run --project backend pre-commit run --all-files`. The hooks are fast staged-file checks; mypy, tsc and the tests stay in the `ci/scripts` gates.

## 7. Test plan

| AC | Test | Level |
| --- | --- | --- |
| AC-2 | `test_health_returns_ok_without_database` | unit (httpx ASGITransport, DB dependency overridden with one that fails if used) |
| AC-3 | `test_ready_returns_ready_when_database_reachable` | integration (testcontainers pgvector) |
| AC-3, AC-5 | `test_ready_returns_503_with_error_shape_when_database_unreachable` | unit (dependency override) |
| AC-4 | `test_settings_rejects_missing_database_url` | unit |
| AC-6 | `test_request_id_is_echoed_when_provided`, `test_request_id_is_generated_when_absent` | unit |
| AC-7 | `test_migrations_upgrade_and_downgrade_cleanly`, `test_vector_extension_enabled_after_upgrade` | integration |
| AC-8 | `test_openapi_routes_declare_summary_and_response_model` | unit (asserts on `app.openapi()`: every operation has a summary and a `$ref` 200 schema. FastAPI ≥0.163 includes routers lazily, so `app.routes` no longer exposes `APIRoute`s) |
| AC-10 | `config throws listing missing API_BASE_URL` | Vitest |
| AC-11, AC-18 | `shows API ready`, `shows API unavailable` (badge); `returns ready on 200`, `returns unavailable on 503`, `returns unavailable on network error` (fetch, MSW) | Vitest + RTL + MSW |
| AC-13, AC-19 | `landing page shows API ready` (waits for the text "API: ready", since the loading skeleton is also `role="status"`) | Playwright against compose, via `ci/scripts/e2e.sh` |
| AC-15 | `docker compose exec api id -u` is not 0; same for `web` | manual check, recorded in sprint log |
| AC-20 | stage a dummy `data/x.pdf` → commit is rejected | manual check, recorded in sprint log |

## 8. Risks and decisions

- **testcontainers on Windows** needs Docker Desktop running, and in Jenkins it needs the Docker socket mounted (ADR-0002). Integration tests are marked `@pytest.mark.integration` so they can be selected or skipped explicitly. They are never skipped silently in CI.
  - **Selection (decided in T5):** plain `uv run pytest` runs everything, integration included, because that is the AC-16 gate. `uv run pytest -m "not integration"` is the fast local loop; the container fixtures are only requested by integration tests, so that run never contacts Docker. If Docker is unreachable, the session's `postgres_container` fixture calls `pytest.fail` with a message saying how to fix it (start Docker / mount the socket, or deselect), so each integration test errors and the run exits non-zero. Nothing is ever auto-skipped.
  - **Fixtures** (`tests/conftest.py`): one session-scoped `PostgresContainer("pgvector/pgvector:pg16", driver="asyncpg")`, stopped at session end (testcontainers' Ryuk reaper also removes it if the process dies); `migrated_database_url` runs `alembic upgrade head` once on the container's default database (sync fixture, because `env.py` calls `asyncio.run()`). Migration tests do not touch that database: `empty_database_url` creates a uniquely named database in the same container per test and drops it (`WITH (FORCE)`) afterwards, so upgrade/downgrade can run from a truly clean state without breaking the shared migrated state. Inside async tests, Alembic commands run via `asyncio.to_thread`.
  - `types-docker` is a dev dependency so `mypy --strict tests` can type `docker.errors.DockerException`; testcontainers itself ships `py.typed`, so no mypy overrides are needed.
  - **Gate inside a container (previewed in T6, for spec 002):** `backend-check.sh` passes in `ghcr.io/astral-sh/uv:0.13.7-python3.12-trixie-slim` with the repo mounted, `-v /var/run/docker.sock:/var/run/docker.sock`, `UV_PROJECT_ENVIRONMENT=/tmp/venv` (so the container does not overwrite the host's `.venv` in a mounted checkout) and `TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal`. Without the override the sibling Postgres container is looked for on the agent's own `localhost` and the integration tests error, and testcontainers' Ryuk reaper is left running. On a Linux Jenkins host the override is the host's Docker bridge gateway (or the agent joins the same network).
- **Migrate on container start** is a local convenience only. Prod uses a one-off task, as noted in §3.6.
- **Committed `schema.d.ts`** creates a drift risk. CI's regenerate-and-diff step (spec 002) mitigates it.
