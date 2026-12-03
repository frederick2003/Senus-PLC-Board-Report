# Senus PLC Board Report

An AI-native web app that prepares a Board Report for Senus PLC. Source PDFs and DOCX files are extracted into a validated database. Metrics are computed from that database, and AI commentary cites the figures it uses.

The project is in Sprint 0 (foundations). The current stack serves an empty landing page that shows whether the API and database are ready. See [`CLAUDE.md`](CLAUDE.md) for the architecture and working rules, and [`sprints/`](sprints/) for progress.

## Quickstart

### Prerequisites

| Tool | Version | Needed for |
| --- | --- | --- |
| Docker with Compose v2 | Engine 25+, Compose 2.24+ (tested on Docker Desktop 28.4, Compose 2.40) | The local stack, backend integration tests, e2e |
| [uv](https://docs.astral.sh/uv/) | 0.11+ (installs Python 3.12 itself) | Backend checks, pre-commit |
| Node.js | 24 LTS (`frontend/.nvmrc`) | Frontend checks, e2e |
| pnpm | 10.10.0, via `corepack enable` (pinned in `frontend/package.json`) | Frontend checks, e2e |
| Bash | Git Bash on Windows | The `ci/scripts/*.sh` gates |

On Windows, run every command below from **Git Bash**.

### 1. Run the stack

```bash
cp .env.example .env
docker compose up -d --build --wait
```

Open <http://127.0.0.1:3000>. The page should read **API: ready**. The API is on <http://127.0.0.1:8000> (`/health`, `/health/ready`, `/docs`).

- **Startup time.** The first build with an empty Docker cache takes several minutes, mostly downloading frontend packages. After that, `up --wait` takes under a minute.
- **Ports.** Ports are published on `127.0.0.1` only. If 3000, 8000 or 5432 is taken, change `WEB_PORT`, `API_PORT` or `DB_PORT` in `.env`.
- **Password.** Keep `POSTGRES_PASSWORD` URL-safe (no `@ : / ? #`): it is used inside the API's `DATABASE_URL`.
- **Stopping.** `docker compose down` stops the stack and keeps the data. `docker compose down -v` also **deletes the database volume**.

### 2. Run the gates

These are the same scripts Jenkins runs. Each one exits non-zero on failure and can be run from any directory.

```bash
bash ci/scripts/backend-check.sh    # ruff format/lint, mypy --strict, pytest (incl. integration tests: needs Docker)
bash ci/scripts/frontend-check.sh   # prettier, eslint, tsc, vitest
bash ci/scripts/e2e.sh              # builds and starts the stack, runs Playwright, then tears it down (down -v)
```

- **`e2e.sh` and your data.** It creates `.env` from `.env.example` if it's missing and removes it afterwards. It deletes the stack's volume when it finishes, so don't run it while you need data in a stack you started yourself.
- **Ports for e2e.** `e2e.sh` uses `WEB_PORT` from the environment or `.env`, for example `WEB_PORT=13000 DB_PORT=15432 bash ci/scripts/e2e.sh`.
- **Linux browser libraries.** On a fresh Linux machine, run `cd frontend && pnpm test:e2e:install` once (as root) to install them.
- **Fast backend run.** `cd backend && uv run pytest -m "not integration"` skips the Docker-based tests.
- **Running the gates inside a container** (for example a CI agent using the host's Docker socket): set `TESTCONTAINERS_HOST_OVERRIDE` to an address where the container can reach the host's published ports (`host.docker.internal` on Docker Desktop). Otherwise testcontainers dials `localhost`, which is the agent container itself.

### 3. Install the pre-commit hooks

```bash
cd frontend && pnpm install && cd ..      # the frontend hook uses the local ESLint and Prettier
cd backend && uv run pre-commit install   # pre-commit is a backend dev dependency
```

The hooks run ruff, ESLint and Prettier on staged files, scan for secrets with gitleaks, and block anything under `data/` and any `*.pdf` or `*.docx` file. To check every file: `uv run --project backend pre-commit run --all-files`.

### 4. Develop on the host (optional)

Each app reads its own env file when run outside compose, and the root `.env` uses compose hostnames (`db`, `api`). Create the host versions first:

```bash
cp backend/.env.example backend/.env           # DATABASE_URL -> 127.0.0.1:5432
cp frontend/.env.example frontend/.env.local   # API_BASE_URL -> http://127.0.0.1:8000
```

If you changed `DB_PORT` or the Postgres credentials in `.env`, update `backend/.env` to match.

```bash
docker compose up -d --wait db                 # just Postgres

cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn --factory app.main:create_app --reload

cd frontend                                    # in a second terminal
pnpm install
pnpm dev
```

Run `pnpm` from inside `frontend/`, not with `pnpm --dir frontend` from the repo root. Corepack picks the pnpm version from the current directory's `package.json`, so at the root a different pnpm runs and fails the version check.

If the host API is on the same port as the compose `api`, stop one of them first (`docker compose stop api`).

### 5. Regenerate the API types

After any backend API change, with the backend running:

```bash
cd frontend && pnpm gen:api    # writes lib/api/schema.d.ts from http://localhost:8000/openapi.json
```

To read from another backend, set `API_BASE_URL` first (`API_BASE_URL=http://127.0.0.1:18000 pnpm gen:api`). Commit the regenerated file and never edit it by hand.

## CI (Jenkins)

Every push and PR is built by a local Jenkins in Docker, and the result shows on the PR as the required `Jenkins` check (spec 002, ADR-0002). The stages run the same scripts as section 2: backend and frontend gates in parallel, then the image builds, then E2E.

1. **First time only:** create the GitHub App, the webhook secret and the smee channel by following [`docs/runbooks/jenkins-github-app.md`](docs/runbooks/jenkins-github-app.md). It ends with Jenkins started and a test delivery received.
2. **Start and stop:**

   ```bash
   docker compose -f ci/jenkins/docker-compose.yml up -d --build --wait   # http://127.0.0.1:8080
   docker compose -f ci/jenkins/docker-compose.yml down
   ```

   Sign in as `admin`, with the password from `ci/jenkins/secrets/admin-password`. Don't run `up --build` while a build is running.
3. **A red check** names the failing stage. **Details** opens the build, with its test reports, coverage and console.
4. **A missing or stuck check:** start Jenkins if it was down; otherwise use **Scan Multibranch Pipeline Now**, a webhook redelivery, or **Build Now**.

The full runbook, covering recovery, the founder-only CI bypass, disk pruning and reviews, is [`docs/runbooks/ci.md`](docs/runbooks/ci.md).

## Project docs

- [`CLAUDE.md`](CLAUDE.md): architecture, principles and workflow. Also `backend/CLAUDE.md` and `frontend/CLAUDE.md`.
- [`specs/`](specs/): requirements, design and tasks for each feature (one `spec.md` from spec 003 on).
- [`docs/ai-workflow.md`](docs/ai-workflow.md): how AI tools were used to build this.
- [`docs/runbooks/`](docs/runbooks/): CI and Jenkins operations.
- [`docs/assumptions.md`](docs/assumptions.md), [`docs/validation.md`](docs/validation.md), [`docs/metrics.md`](docs/metrics.md): what is assumed, how outputs were checked, and how each metric is defined.
