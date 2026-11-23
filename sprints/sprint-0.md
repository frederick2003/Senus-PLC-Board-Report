# Sprint 0: Foundations

| | |
| --- | --- |
| **Dates** | Mon 16 Nov – Sun 22 Nov 2026 |
| **Goal** | Anyone can clone the repo, run one command, and get a working (empty) stack. Every push is checked by Jenkins. Every open architectural decision is recorded. |
| **Branch** | `feat/001-dev-environment`, `feat/002-jenkins-ci`, `chore/sprint-0-docs` → `dev` |
| **Status** | Closed Mon 23 Nov 2026. Goal partly met (see Sprint review) |
| **Linear** | Team document "Sprint 0: Foundations"; Project 001 milestone `Sprint 0` |

## Committed

| ID | Item | Type | Spec | Status |
| --- | --- | --- | --- | --- |
| 001 | Dev environment and app scaffold (backend, frontend, Postgres+pgvector, docker compose, test harnesses, pre-commit) | Spec | `specs/001-dev-environment/` | **Done**: all 15 tasks merged (PRs #2–#17); every AC and NFR verified (`requirements.md` §Verification). Linear SEN-2 to SEN-17 |
| 002 | Jenkins CI pipeline (JCasC controller, Docker agents, multibranch + GitHub status checks, parallel quality gates) | Spec | `specs/002-jenkins-ci/` | **Not started → Sprint 1** |
| ADR-0001 | Record architecture decisions (adopt ADRs) | ADR | `docs/adr/` | **Not started → Sprint 1** (SEN-18) |
| ADR-0002 | CI/CD on Jenkins: hosting (EC2 + instance role), agents, pipeline-as-code | ADR | `docs/adr/` | **Not started → Sprint 1** (SEN-19) |
| ADR-0003 | IaC tool: Terraform vs AWS CDK | ADR | `docs/adr/` | **Not started → Sprint 1** (SEN-22) |
| ADR-0004 | Auth: Amazon Cognito vs app-managed JWT | ADR | `docs/adr/` | **Not started → Sprint 1** (SEN-23) |
| ADR-0005 | Background jobs: SQS + worker vs in-process task runner | ADR | `docs/adr/` | **Not started → Sprint 1** (SEN-24) |
| ADR-0006 | Embedding model and vector store (Bedrock embeddings + pgvector) | ADR | `docs/adr/` | **Not started → Sprint 1** (SEN-25) |
| C-1 | Document catalogue: `data-catalog.yaml` (file, SHA-256, doc type, entity, period, version/status) for all 20 source files | Chore | n/a | **Not started → Sprint 1** (SEN-20) |
| C-2 | Docs skeletons: `docs/assumptions.md`, `docs/validation.md`, `docs/ai-workflow.md`, `docs/metrics.md` | Chore | n/a | **Partly done → Sprint 1** (SEN-21): `docs/ai-workflow.md` exists; the other three don't |
| C-3 | Decide whether `*/CLAUDE.md` files are committed | Decision | n/a | Done: committed (un-ignored 15 Nov) |

## Stretch

| ID | Item | Notes |
| --- | --- | --- |
| 003 | AWS foundation: IaC skeleton (state backend, ECR repos, S3 docs bucket, Jenkins EC2 + IAM role) | Not started. Depends on ADR-0003, so it moves to Sprint 2 at the earliest. |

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

- **Mon 23 Nov (after the sprint):** PR #18 (SEN-1) merged. It sets up Linear team `SEN` (projects, backfilled issues and the agent context document) and CodeRabbit PR review (`.coderabbit.yaml`). PR #17 (T15) merged, so spec 001 is **Shipped** and Linear Project 001 is Completed. Sprint 0 closed (SEN-26).

## Sprint review

_Closed Mon 23 Nov 2026. Linear: "Sprint 0: Foundations" (SEN team document)._

**Goal:**
- **Met:** clone, run one command, get a working stack. Spec 001 is shipped.
- **Not met:**
  - "Every push is checked by Jenkins" (spec 002 not started).
  - "Every open architectural decision is recorded" (no ADRs written).

| Committed | Done | Carried to Sprint 1 |
| --- | --- | --- |
| 11 items (1 spec, 6 ADRs, 3 chores, 1 decision) | 2 (spec 001, C-3) | 9 (spec 002, ADR-0001 to ADR-0006, C-1, C-2 [partly done]) |

**Shown:**
- `cp .env.example .env && docker compose up -d --build --wait` brings up `db`, `api` and `web`. The landing page shows **API: ready**. Stopping `db` switches it to **API: unavailable** within about 3 s, and starting `db` again brings it back.
- All three gates pass on Windows and on a clean Linux container:
  - `backend-check.sh`: 37 tests
  - `frontend-check.sh`: 14 tests
  - `e2e.sh`: 1 Playwright test
- The pre-commit hooks reject a source PDF and a fake AWS key.

**Evidence:**
- Spec 001 ACs: AC-1 to AC-22 and NFR-1 to NFR-3 are all ticked, with evidence in `specs/001-dev-environment/requirements.md` §Verification.
- Per-task evidence is in `tasks.md`.
- The cross-platform run is in the 21 Nov log above.

**PRs merged into `dev`:** #2–#18 (17 PRs). Each PR got a human review, and from #18 onwards a CodeRabbit review too.

**Not done, and why:** spec 001 had 15 tasks and took the whole sprint. The 20 Nov scope check flagged this. Spec 002 and the ADRs need little code but need decisions. They were deliberately left until 001 was green, rather than half-done in parallel.

**Scope changes during the sprint:**
- AC-13 was reworded on 21 Nov: under 3 minutes once images are built. A fully cold build takes about 6 minutes, mostly `pnpm install`.
- Spec 003 (AWS foundation) stays a stretch goal and is now Sprint 2 at the earliest.

## Retro

_Drafted by the agent from the daily log and `docs/ai-workflow.md`. The founder should edit it before it's final._

- **Keep:**
  - Writing per-task evidence into `tasks.md` as each task lands. T15's sign-off was a check, not an investigation.
  - Parallel worktrees, one agent per independent task, with the main session re-running every gate itself before pushing.
  - Recording deviations in `design.md` in the same PR.
- **Change:**
  - **Commit to less.** 11 items were committed and 2 were done. The ADRs were never started because spec 001 alone filled the week. From Sprint 1, size the commitment from the previous sprint's actual throughput.
  - Mon–Thu had no log entries. Write one line a day, even if it's "no progress".
  - Never bypass git hooks. It happened once during T13 and was caught and logged.
- **Try:**
  - Start each sprint with the ADRs that block the sprint's spec. Decisions are cheaper before code.
  - Request Bedrock model access now. It was a day-1 risk in Sprint 0 and is still open.
  - Close each sprint with the routine in CLAUDE.md §8, and mirror the sprint file to a Linear document.
