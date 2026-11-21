# Sprint 0: Foundations

| | |
| --- | --- |
| **Dates** | Mon 16 Nov – Sun 22 Nov 2026 |
| **Goal** | Anyone can clone the repo, run one command, and get a working (empty) stack. Every push is checked by Jenkins. Every open architectural decision is recorded. |
| **Branch** | `feat/001-dev-environment`, `feat/002-jenkins-ci`, `chore/sprint-0-docs` → `dev` |

## Committed

| ID | Item | Type | Spec | Status |
| --- | --- | --- | --- | --- |
| 001 | Dev environment and app scaffold (backend, frontend, Postgres+pgvector, docker compose, test harnesses, pre-commit) | Spec | `specs/001-dev-environment/` | In progress: requirements and design approved; All 15 tasks implemented and every AC verified (`requirements.md` §Verification); T1–T12 merged, T13–T15 in review |
| 002 | Jenkins CI pipeline (JCasC controller, Docker agents, multibranch + GitHub status checks, parallel quality gates) | Spec | `specs/002-jenkins-ci/` | Not started |
| ADR-0001 | Record architecture decisions (adopt ADRs) | ADR | `docs/adr/` | Not started |
| ADR-0002 | CI/CD on Jenkins: hosting (EC2 + instance role), agents, pipeline-as-code | ADR | `docs/adr/` | Not started |
| ADR-0003 | IaC tool: Terraform vs AWS CDK | ADR | `docs/adr/` | Not started |
| ADR-0004 | Auth: Amazon Cognito vs app-managed JWT | ADR | `docs/adr/` | Not started |
| ADR-0005 | Background jobs: SQS + worker vs in-process task runner | ADR | `docs/adr/` | Not started |
| ADR-0006 | Embedding model and vector store (Bedrock embeddings + pgvector) | ADR | `docs/adr/` | Not started |
| C-1 | Document catalogue: `data-catalog.yaml` (file, SHA-256, doc type, entity, period, version/status) for all 20 source files | Chore | n/a | Not started |
| C-2 | Docs skeletons: `docs/assumptions.md`, `docs/validation.md`, `docs/ai-workflow.md`, `docs/metrics.md` | Chore | n/a | In progress: `docs/ai-workflow.md` started (20 Nov) |
| C-3 | Decide whether `*/CLAUDE.md` files are committed | Decision | n/a | Done: committed (un-ignored 15 Nov) |

## Stretch

| ID | Item | Notes |
| --- | --- | --- |
| 003 | AWS foundation: IaC skeleton (state backend, ECR repos, S3 docs bucket, Jenkins EC2 + IAM role) | Depends on ADR-0003. Moves to Sprint 1 if not started by Thu. |

## Out of scope this sprint

Domain data model, extraction, metrics, auth implementation, any production deploy.

## Risks

| Risk | Mitigation |
| --- | --- |
| Jenkins on a local Windows host can't receive GitHub webhooks | Run a local Jenkins for pipeline development and trigger it manually or by polling. Use webhooks once Jenkins is on EC2 (spec 003). |
| Docker-in-Docker for Jenkins agents (testcontainers and compose inside CI) | Mount the host Docker socket for the agent. Document the trade-off in ADR-0002. |
| Bedrock model access must be requested per model or region | Request Claude and embedding model access on day 1, even though they're first used in Sprint 2. |
| AWS spend | Set a billing alarm on day 1, and stop the Jenkins EC2 instance when idle. |

## Daily log

- **Sun 15 Nov (pre-sprint):** CLAUDE.md, Sprint 0 plan and spec 001 committed; requirements and design approved. T1 (repo hygiene) merged (PR #2). T2 (backend scaffold, `/health`) and T7 (frontend scaffold, Zod config) implemented and gated; evidence in `specs/001-dev-environment/tasks.md`.
- **Mon 16 Nov:**
- **Tue 17 Nov:**
- **Wed 18 Nov:**
- **Thu 19 Nov:**
- **Fri 20 Nov:** T2 (PR #3) and T7 (PR #4) merged into `dev`. Reviewed T1/T2/T7 against spec 001: all claimed ACs met. Follow-ups in `chore/001-review-fixes`: `@types/node` to `^24`, typescript-eslint `strict` preset added (matches design §4.4), design §3.1 updated to the `load_settings`/`get_settings(request)` split, `format:check` added to the planned `frontend-check.sh`, `docs/ai-workflow.md` started. Confirmed that `pnpm tsc --noEmit` passes on a tree with no `next-env.d.ts` or `.next/`. **Scope risk:** 12 of 15 tasks in 001 remain with two days left. Proposal: finish 001, ADR-0001/0002 and C-1 this sprint; move spec 002 and ADR-0003 to ADR-0006 to Sprint 1 (decide at review).
- **Sat 21 Nov:** Review fixes (PR #5) and T3–T6 and T8–T12 merged into `dev` (PRs #6–#14). T13 (pre-commit): the hooks pass on all files. A real `git commit` of a dummy `data/x.pdf` was rejected by `forbid-source-documents`, and gitleaks caught a fake AWS key. Evidence is in `specs/001-dev-environment/tasks.md`.
- **Sat 21 Nov (T15, AC-22):** I ran every Quickstart and CLAUDE.md §13 command in a fresh clone of `feat/001-docs`, using one script per platform, with exit code and duration recorded per step.

  | Step | Windows 11, Git Bash, Docker Desktop 28.4 | Linux container (`node:24.22.3-trixie-slim`, uv 0.13.7) |
  | --- | --- | --- |
  | Ports (WEB/DB/API) | 13000 / 15432 / 8000 (3000 and 5432 in use) | 3000 / 15432 / 8000 |
  | `docker compose up -d --build --wait` | ✓ 23 s (warm build cache) | ✓ 334 s (near-cold build: 101 s `pnpm install`) |
  | Page "API: ready", `/health`, `/health/ready`, `/docs` | ✓ | ✓ |
  | `down`, then `up -d --wait` (built images), `down -v` | ✓ 13 s up | ✓ 20 s up |
  | `backend-check.sh` | ✓ 37 passed | ✗ 3 integration errors with `--network host`; ✓ 37 passed on the bridge network with `TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal` |
  | `frontend-check.sh` | ✓ 14 passed | ✓ 14 passed |
  | `pnpm test:e2e:install` | n/a | ✓ |
  | `e2e.sh` | ✓ 1 passed | ✓ 1 passed |
  | `pytest -m "not integration"` | ✓ 34 passed | ✓ 34 passed |
  | `pre-commit install` + `run --all-files` | ✓ all hooks pass | ✓ all hooks pass |
  | Host run: `up db`, `alembic upgrade head`, `uvicorn`, `pnpm dev` | ✓ `ready`, "API: ready" | ✓ `ready`, "API: ready" |
  | `pnpm gen:api` | ✓ no diff | ✓ no diff |

  The Linux failure came from the harness: Docker Desktop host networking doesn't forward testcontainers' random ports. The README now says how to run the gates inside a container, and spec 002 needs this for Jenkins agents. **Spec 001 is complete** pending merge of the open PRs.

## Sprint review

_What was demoed, which ACs were met, and evidence links._

## Retro

- **Keep:**
- **Change:**
- **Try:**
