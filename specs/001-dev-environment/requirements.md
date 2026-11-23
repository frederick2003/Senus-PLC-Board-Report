# 001: Dev environment and app scaffold: Requirements

| | |
| --- | --- |
| **Status** | Approved, 15 Nov 2026 |
| **Sprint** | 0 |
| **Depends on** | none |
| **Unblocks** | 002 (Jenkins CI), every later feature spec |
| **Linear** | [001 Dev environment and app scaffold](https://linear.app/myzentry/project/001-dev-environment-and-app-scaffold-19d9737c27c3) (tasks SEN-2 to SEN-17) |

## Context

Before any domain work, we need a working skeleton for the backend, frontend and database. It should run identically on a developer's machine and inside Jenkins Docker agents, follow the conventions in `backend/CLAUDE.md` and `frontend/CLAUDE.md`, and already contain the quality gates that every later task must pass. Assessors will clone the repo, so "clone → one command → running app" is also a deliverable in its own right.

## User stories

- **US-1:** As a **developer**, I want to start the full stack with one command so that I can work on any layer without manual setup.
- **US-2:** As a **developer**, I want the quality gates (format, lint, type-check, tests) to exist and pass on the empty scaffold so that every later change starts from green.
- **US-3:** As an **assessor**, I want to clone the repo and see the app running locally by following a short README quickstart.
- **US-4:** As the **CI pipeline** (spec 002), I want every check to be runnable as a single non-interactive command in a Linux container so that Jenkins stages are thin wrappers.

## Acceptance criteria

### Backend

- **AC-1:** `backend/` is a uv-managed Python 3.12 project with the `src/app/` layout from `backend/CLAUDE.md`. `uv sync` installs it from a committed `uv.lock`.
- **AC-2:** The FastAPI app is built by an app factory. `GET /health` returns `200 {"status": "ok"}` without touching the database (liveness check).
- **AC-3:** `GET /health/ready` returns `200 {"status": "ready"}` when Postgres is reachable. Otherwise it returns `503` with the standard error shape `{"code": "database_unavailable", "detail": "..."}` (readiness check).
- **AC-4:** Configuration comes from a single typed `Settings` class (pydantic-settings). Every variable is listed with a safe placeholder in `.env.example`, and the app refuses to start if a required variable is missing.
- **AC-5:** Domain errors are mapped to HTTP by one exception handler, so every error response has the shape `{"code", "detail"}`.
- **AC-6:** Logging is structured JSON (structlog). Every request log line includes `request_id` (taken from the `X-Request-ID` header or generated), `path`, `status` and `duration_ms`, and the response echoes `X-Request-ID`.
- **AC-7:** Alembic is configured for async SQLAlchemy. The first migration enables the `vector` extension. `alembic upgrade head` followed by `alembic downgrade base` both succeed on a clean database.
- **AC-8:** The OpenAPI schema is served at `/openapi.json`, and every route declares `summary` and `response_model`.

### Frontend

- **AC-9:** `frontend/` is a Next.js 15 (App Router) project with React 19, TypeScript strict, Tailwind and pnpm (version pinned via `packageManager`), using the `app/`, `features/`, `components/ui/`, `lib/` layout from `frontend/CLAUDE.md`.
- **AC-10:** Env vars are validated with Zod in `lib/config.ts` at startup. A missing `API_BASE_URL` fails fast with a clear message.
- **AC-11:** The landing page is a Server Component. It calls the backend `/health/ready` through `lib/api/client.ts` and shows "API: ready" or "API: unavailable", with no client-side fetch. The route has `loading.tsx` and `error.tsx`.
- **AC-12:** `pnpm gen:api` generates `lib/api/schema.d.ts` from the running backend's OpenAPI schema, and the API client is typed from it.

### Local stack

- **AC-13:** `docker compose up -d --build --wait` from the repo root starts `db` (pgvector on Postgres 16), `api` and `web`, each with a healthcheck. Once the images are built, all three report `healthy` within 3 minutes, starting from an empty database volume, and `http://127.0.0.1:3000` shows "API: ready". A first build with no Docker cache completes without manual steps; its time depends on the network and is not bounded (see Decision 4).
- **AC-14:** The `api` container runs `alembic upgrade head` before serving. Database data persists in a named volume across restarts.
- **AC-15:** Images are multi-stage builds that run as a non-root user. The production stages contain no dev dependencies.

### Quality gates and tests

- **AC-16:** The backend gate `uv run ruff format --check . && uv run ruff check . && uv run mypy --strict src && uv run pytest` passes.
- **AC-17:** The backend tests include a unit test for `/health` and an integration test for `/health/ready` against a real Postgres started by testcontainers. They also include a test for the 503 path that overrides the DB dependency (no patching).
- **AC-18:** The frontend gate `pnpm lint && pnpm tsc --noEmit && pnpm test` passes. It includes RTL tests of the status component for both the ready and unavailable states, and MSW-backed tests of the readiness fetch for 200, 503 and network-failure responses.
- **AC-19:** A Playwright smoke test opens the landing page against the compose stack and asserts "API: ready". It runs with `pnpm test:e2e`.
- **AC-20:** pre-commit hooks run ruff, ESLint/Prettier on staged files, and gitleaks (secret scan). They also block committing files under `data/` or any `*.pdf` / `*.docx`.

### Documentation

- **AC-21:** The README has a **Quickstart** section with prerequisites (Docker, uv, Node and pnpm versions), the compose command, and how to run each gate. CLAUDE.md §13 Commands is updated to match.
- **AC-22:** Every command in the Quickstart and in §13 was run successfully on Windows (Docker Desktop) and inside a Linux container, and the evidence is noted in the sprint log.

## Non-functional requirements

- **NFR-1:** No secrets in the repo; `.env` is gitignored and `.env.example` is committed.
- **NFR-2:** Pinned toolchain versions: Python 3.12, Node 24 LTS, pnpm via `packageManager`, and exact base image tags.
- **NFR-3:** Every check runs non-interactively with a non-zero exit code on failure, which is a prerequisite for spec 002.

## Out of scope

- Jenkins pipeline (spec 002) and any AWS resources (spec 003)
- Authentication and users (Sprint 4)
- Domain models, extraction worker and the `worker` compose service (Sprint 1)
- UI design system and branding beyond Tailwind defaults

## Decisions (resolved 15 Nov 2026)

1. **Next.js version:** stay on **Next.js 15**, as pinned in `frontend/CLAUDE.md`.
2. **Task runner:** **none**. The gate commands live in `ci/scripts/*.sh`. This spec creates them and Jenkins (spec 002) calls the same scripts.
3. **Sub-folder CLAUDE.md files:** committed (removed from `.gitignore`).
4. **AC-13 reworded (21 Nov 2026).** The original wording, "within 3 minutes on a cold machine", is not met as written. On the dev machine, measured in T11:
   - a fully uncached build (`--no-cache`) took 360 s, 206 s of it `pnpm install` downloading 473 packages;
   - with a warm build cache, `up --build --wait` took 50 s;
   - with built images and an empty volume, it took about 24 s.

   The uncached build time depends on the network, not on the stack, so the 3-minute bound now applies once images are built. The README warns that the first build takes several minutes. Caching the first build in CI (a registry cache or a prebuilt dependency image) belongs to spec 002/003.
