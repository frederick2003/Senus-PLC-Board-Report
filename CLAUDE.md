# CLAUDE.md: Senus PLC Board Report Platform

This file is the root guide for AI-assisted work in this repo. It holds the rules that apply to every directory. `backend/CLAUDE.md` and `frontend/CLAUDE.md` add stack-specific conventions on top; when they disagree with this file, the more specific file wins for code in its directory.

Background reading, in order: `Project-Context.md` (the brief, distilled), `Project-Requirements.md` (the role and core stack), then the active sprint file in `sprints/`.

## 1. What we are building

We are building an AI-native, full-stack web app that prepares a **Board Report** for **Senus PLC**. Its audience is Management, the Board, Equity Investors and Credit Providers. A CEO logs in and sees interactive financial metrics (growth, profitability, cash and liquidity, solvency, returns), each one traceable to the source document, with AI commentary grounded in the stored figures.

The part assessors will weigh most is the **extraction pipeline**: source PDFs/DOCX → structured, validated database → deterministic financial model → Board Report UI.

Deliverables are a deployed URL on AWS, a public GitHub repo, a README (architecture, technologies, AI-assisted workflow, assumptions, validation), a YouTube demo, and an optional one-page write-up.

**Deadline: Mon 21 Dec 2026** is the earliest date the founder may be asked to submit, so everything must be submittable by **Sun 20 Dec** (decided 3 Dec, SEN-45). Scope trade-offs are in §8.

## 2. Non-negotiable principles

1. **Provenance on every number.** Every extracted figure stores its source document, page (or DOCX paragraph or table), the raw text snippet, the extraction run ID, the model ID, and a confidence score. If a figure has no provenance, it does not go into the database.
2. **LLMs never do arithmetic.** LLMs extract and explain. All metrics come from pure, unit-tested Python functions in the metrics layer.
3. **Validate before trusting.** Extracted statements must pass checks before they are marked `validated`: the balance sheet balances, subtotals sum, the cash flow ties to the movement in balance-sheet cash, and the same figure agrees across documents (e.g. the H1 press release against the interim accounts, the prelim against the annual report). Failures are stored and shown in the UI, never silently dropped.
4. **Grounded AI output.** Commentary and Q&A may only use figures from the database, and each claim cites the figure IDs it relies on. If the data cannot answer a question, the system says so.
5. **Show what we don't have.** If a metric can't be computed at the disclosed granularity (e.g. MoM, bookings, DSCR with no debt service), the UI shows "not disclosed", with the reason recorded in `docs/assumptions.md`. We never invent or interpolate.
6. **Everything is reproducible.** Prompts, schemas and model IDs are versioned. Re-running extraction on the same inputs and versions gives comparable output, and the run is logged.

## 3. Domain facts to keep in mind

- Currency is **EUR**. Store amounts as integer cents or `Decimal`, never floats. Record the unit each document reports in (€, €'000) and normalise on ingest.
- The financial year ends **30 June**. Periods are `FY2025` (to 30 Jun 2025), `H1 FY2026` (to 31 Dec 2025), `FY2026` (to 30 Jun 2026). The direct listing (Euronext Access+ Dublin) was on 22 Dec 2025.
- Senus PLC, Senus Limited and ADF Farm Solutions Limited are **one legal company** (Irish reg. no. 605800) under three successive names: it was renamed Senus Limited on 10 Dec 2025 and re-registered as Senus PLC on 17 Dec 2025. Its subsidiaries are ADF Farm Solutions (UK) Ltd and Loamin Ltd (acquired 14 Nov 2025). Each figure records its reporting entity and its basis (consolidated group or company-only). `data-catalog.yaml` maps the name on each document to the entity.
- Some releases exist in more than one version, and **file names mislead**: of the two FY2026 results notifications, `...VFINAL-APPROVED10092026` is the earlier, superseded one, and `...V25092026` replaced it. Decide version and status from content and date. Record them in `data-catalog.yaml` and follow its precedence rules: audited and final beats unaudited and preliminary, and any conflict is stored as a validation finding.
- **Four source PDFs are scans with no text layer**, including the FY2026 annual report and the FY2025 consolidated statements, so they need OCR or a vision model. **Four `.docx` files are actually PDFs.** Detect the format from the file's content, never from its extension (`data-catalog.yaml`).
- Benchmarks from the brief: FY2025 revenue €836,991; 138 customer accounts; Senus 2030 target of ≥50% sales CAGR for 2026–2030.

## 4. Architecture (target)

```
            ┌──────────────── one EC2 instance, docker compose ─────────────────┐
            │  ┌──────────────┐          ┌─────────────────────┐                │
  CEO ─────►│  │ Caddy (TLS)  │────────► │ Next.js app (web)   │                │
   HTTPS    │  └──────────────┘          └──────────┬──────────┘                │
            │   only public ports                   │ server-side, OpenAPI      │
            │                                       ▼ (compose network only)    │
            │  ┌─────────────────────────────────────────────┐                 │
            │  │ FastAPI (api)  /reports /metrics /documents │                 │
            │  │                /findings /ask               │                 │
            │  │  in-process extraction runner (ADR-0005)    │──► Anthropic API (Claude)
            │  │  parse→classify→extract→validate→load       │──► embeddings (ADR-0006)
            │  └──────┬───────────────────────────┬──────────┘                 │
            │         ▼                           │                            │
            │  ┌────────────────────────────────┐ │                            │
            │  │ PostgreSQL 16 + pgvector (db)  │ │                            │
            │  │ documents, chunks, periods,    │ │                            │
            │  │ facts(+source), validations,   │ │                            │
            │  │ metrics, commentary            │ │                            │
            │  └────────────────────────────────┘ │                            │
            └─────────────────────────────────────┼────────────────────────────┘
                                                  ▼
                              S3: raw source documents, nightly pg_dump backups
```

- **Hosting (ADR-0009):** a single EC2 instance runs the same compose stack as local development, plus Caddy for TLS, provisioned with Terraform (ADR-0003). Only Caddy publishes ports; the browser reaches only Next.js, which calls FastAPI on the compose network (ADR-0004). This replaces the earlier target of ECS Fargate, RDS and an ALB. Postgres runs in a container with a nightly `pg_dump` to S3. Extraction runs in-process in the API container (ADR-0005), not in an SQS worker.
- **Pipeline stages** (each a named, separately testable function in `backend/src/app/llm/` or `services/extraction/`): `ingest` (hash and store in S3, register the document) → `parse` (text, tables and page map from PDF/DOCX; Claude vision for scans) → `classify` (doc type, period, entity) → `extract` (schema-constrained Claude call returning Pydantic models) → `validate` (accounting identities and cross-document checks) → `load` (upsert facts with provenance) → `embed` (chunks into pgvector for RAG).
- **Metrics layer:** a pure Python module, one function per metric, documented formulas, with golden-value tests against hand-checked figures.
- **AI layer:** commentary generation and a Q&A assistant over pgvector retrieval plus structured facts, with citations.
- Architectural decisions go in `docs/adr/NNNN-title.md`, following ADR-0001 and `docs/adr/README.md`: Nygard format, one decision per file, accepted ADRs never edited (supersede them instead). Cite an ADR by its ID rather than restating its reasoning. Decided on 3 Dec (SEN-45): IaC (ADR-0003, Terraform), auth (ADR-0004, app-managed JWT), background jobs (ADR-0005, in-process runner), hosting and CD (ADR-0009, one EC2 instance; supersedes ADR-0002 in part), and LLM provider (ADR-0010, the Anthropic API). The embedding model (ADR-0006) is decided when spec 006 starts.

## 5. Tech stack

| Layer         | Choice                                                                                   |
| ------------- | ---------------------------------------------------------------------------------------- |
| Frontend      | Next.js 15 (App Router), React 19, TypeScript strict, Tailwind, TanStack Query, Recharts or similar, pnpm |
| Backend       | Python 3.12, FastAPI, Pydantic v2, async SQLAlchemy 2.0 + asyncpg, Alembic, uv           |
| AI            | Anthropic API (Claude) for extraction, vision OCR of scans, commentary and Q&A (ADR-0010); embedding model TBD (ADR-0006); pgvector |
| Data          | PostgreSQL 16 + pgvector (a container, locally and on EC2); S3 for documents and backups |
| Testing       | pytest (+ testcontainers for Postgres), Vitest + RTL + MSW, Playwright for E2E           |
| Quality       | ruff, mypy --strict, ESLint, tsc, pre-commit                                             |
| DevOps        | Docker, docker compose (local and prod), Jenkins CI (declarative `Jenkinsfile`, JCasC, Docker agents, runs locally), EC2 + Caddy, Terraform under `infra/`, deploy script `ci/scripts/deploy.sh` |
| Observability | structlog JSON logs → CloudWatch; LLM token and cost logging per call                    |

Claude model IDs (e.g. `claude-sonnet-5-5` for bulk extraction, `claude-opus-5-5` for hard pages and commentary, confirmed by the eval set) live in `Settings`, never in code. `ANTHROPIC_API_KEY` comes from `.env` locally and from SSM Parameter Store on EC2. Tests never call a real LLM; they use the fake `LLMClient` (see `backend/CLAUDE.md` §13).

## 6. Repository layout

```
CLAUDE.md                 this file
specs/NNN-<feature>/      spec.md (from 003 on); 001 and 002 use requirements.md, design.md, tasks.md
sprints/sprint-N.md       sprint goal, committed specs, daily log, review, retro
docs/
  adr/                    architecture decision records
  assumptions.md          every assumption and "not disclosed" metric, with its reason
  validation.md           how outputs were checked, with results
  ai-workflow.md          AI-assisted dev log: tools, prompts, agents, what was accepted or rejected
  metrics.md              metric definitions and formulas
backend/                  FastAPI app, extraction pipeline, metrics (see backend/CLAUDE.md)
frontend/                 Next.js app (see frontend/CLAUDE.md)
AI/                       prompt experiments, eval sets and notebooks (not production code)
infra/                    IaC for AWS
data/                     local source documents (gitignored; prod copies live in S3)
docker-compose.yml        Postgres+pgvector, API (with the in-process extraction runner), web; the same stack runs on EC2
Jenkinsfile               CI/CD pipeline (declarative)
ci/jenkins/               Jenkins controller image, plugins.txt, casc.yaml (JCasC), agent images
```

`data/` and `*.pdf` are gitignored. Code must never assume the documents are in the repo. Sources are loaded via a seed script (local folder → S3), and the document catalogue (path, SHA-256, real format, doc type, entity, basis, period, unit, audit status, version status and precedence rules) is committed to `data-catalog.yaml` so the corpus is reproducible.

## 7. Spec-driven workflow

No feature code is written without a spec. From spec 003 on, specs are **lean** (decided 3 Dec for the 21 Dec deadline, SEN-45): one file, `specs/NNN-<feature>/spec.md`, with three sections.

1. **Requirements:** user stories ("As a Board member, I want…"), numbered, testable acceptance criteria (`AC-1`, `AC-2`, …), and what is out of scope, including what is cut first if time runs short.
2. **Design:** data model changes (with an ERD in Mermaid), API contracts, a UI sketch, the flow, error cases and the test plan, kept to what the tasks need. A significant decision becomes a short ADR.
3. **Tasks:** an ordered checklist. Each task references the ACs it satisfies and names its tests. Each task should fit in one PR.

Then:

4. **Implement:** work task by task. Tests come first or alongside the code, and each test name references the AC it covers where it helps.
5. **Verify:** every AC is checked off with evidence (a test name, a screenshot or a command output). The spec is updated if the implementation deviated.

When asked to "start feature X", Claude drafts the whole `spec.md` and stops **once** for the founder's review. When asked to implement, Claude works from its Tasks section and ticks items off as they land. Specs 001 and 002 keep their three-file layout.

The spec lifecycle and how it maps to Linear are in `specs/README.md`. Each spec has a Linear Project in team `SEN` with the same name. When a spec is Approved, one issue is created per task group (about 3–6 per spec), not per task. Bugs, chores and ADRs are standalone issues. Linear holds **state** (what is in flight, hand-offs); the spec holds **intent**; this file and the code hold **facts**. Start each session with the Linear document "Senus: agent context (read first)".

## 8. Sprints

We run weekly sprints, Monday to Sunday. Each `sprints/sprint-N.md` holds the goal, the committed specs and tasks, a short daily log, a demo note and a retro. Each sprint file is mirrored by a Linear team document in `SEN` named `Sprint N: <title>`, so the sprint's state is readable without opening the repo.

**During the sprint:** add one line to the daily log each working day, even if it is "no progress". Update an item's status in the Committed table when it changes.

**End of sprint (on the last day, or at the first session after it ends):**

1. **Close the sprint file.**
   - Set every Committed and Stretch row to its final status: Done (with PR or issue IDs), or "→ Sprint N+1" with the reason.
   - Set the header **Status** to "Closed <date>".
   - Fill in **Sprint review**: whether the goal was met, done vs carried counts, what was shown, AC evidence links, PRs merged, and scope changes.
   - Fill in **Retro** (Keep / Change / Try). If an agent drafts it, mark it as a draft for the founder to edit.
2. **Update Linear.**
   - Retitle slipped issues from `[S<n>]` to `[S<n+1>]` and move their due dates.
   - Set Projects whose specs shipped to Completed.
   - Add a `Sprint <n+1>` milestone to each Project that has work in the new sprint.
3. **Mirror to Linear.** Update the `Sprint N: <title>` team document so it matches the closed file. It holds the goal, the outcome per item with issue links, the review, and the retro.
4. **Open the next sprint.**
   - Create `sprints/sprint-<n+1>.md` from the previous file's structure, with carried-over items first. Size the commitment from the last sprint's actual throughput.
   - Mark it **Proposed** until the founder confirms it.
   - Create its Linear document.
   - Adjust the roadmap below if dates shift.
5. **Hand off.** Update the Linear context document (current focus, decisions log), and log the session in `docs/ai-workflow.md`. Commit the sprint files through a `chore/` PR into `dev`.

**Lighter routine until submission (decided 3 Dec, SEN-45):** the daily log is one line, the review is the outcome per item, and the retro is three lines. Sprint 4 closes after submission.

Planned roadmap. It shifted one sprint twice: at the Sprint 0 review (SEN-27) and at the Sprint 1 close (SEN-43). On **3 Dec** the founder set the deadline (Mon 21 Dec, see §1), and the old Sprints 3–8 were compressed into Sprints 3 and 4 (SEN-45).

| Sprint | Dates | Goal |
| ------ | ----- | ---- |
| 0 | 16–22 Nov | Foundations: repo scaffold, docker compose, test harnesses, pre-commit (spec 001, shipped) |
| 1 | 23–29 Nov | Decisions, CI and the corpus: ADRs, Jenkins CI (spec 002). Closed with the goal partly met (CI only) |
| 2 | 30 Nov–6 Dec | Re-plan, decide, close CI: document catalogue, spec 002 shipped, ADR-0003/0004/0005/0009/0010, Anthropic API smoke call, specs 003 and 004 approved |
| 3 | 7–13 Dec | Skeleton live, extraction end to end: spec 003 (EC2 deploy, live HTTPS URL by Tue 8 Dec); spec 004 (data model, ingest, parse with vision OCR, classify, extract, validate, load with provenance, eval accuracy); spec 005 approved |
| 4 | 14–20 Dec | Board Report, AI, submission: spec 005 (metrics with golden tests, API, auth, dashboard, drill-down, findings view); spec 006 (commentary, then Q&A); freeze Fri 18 Dec; docs Sat; demo recorded Sun 20 Dec |
| — | Mon 21 Dec | Buffer: submit only, no feature work |

**Cut order if we slip:** (1) Q&A and embeddings; (2) solvency and returns tabs shown as "not disclosed"; (3) PDF export, replaced by a print view; (4) Playwright on the deployed URL, replaced by a curl smoke test; (5) the one-page write-up. Provenance, validation findings, deterministic metrics and the live deploy are never cut.

## 9. Git and multi-agent workflow

- Branches: `main` holds released, deployable code. `dev` is for integration. Feature branches are `feat/NNN-short-name`, `fix/...` or `chore/...`, cut from `dev`.
- Commits use Conventional Commits (`feat(extraction): add balance sheet schema`). Commit or push only when asked.
- Every change goes through a PR into `dev`, the required `Jenkins` check must be green, and the PR description links the spec and the ACs it covers. While Jenkins runs locally (it stays local until after submission, ADR-0009), the founder alone may bypass the check, using the repository ruleset's admin bypass. The bypass is allowed only when Jenkins can't be started, only when all three `ci/scripts` gates pass locally at the PR head SHA, and after a bypass the target branch is frozen: nothing else merges into it until Jenkins has built the bypassed merge commit green. If that build is red, only fix PRs may merge, each cut from the frozen branch and merged with a green `Jenkins` check, never by bypass, and the freeze lifts when Jenkins builds the resulting head green (ADR-0007). The PR then records a **CI bypass** section with the reason, the head SHA and the gate results. Agents never bypass the check or merge with `--admin` (ADR-0002). The PR title includes the Linear issue ID (`SEN-N`), so Linear links the PR and moves the issue. `dev` → `main` is the release step; the founder then runs the deploy script (§11).
- **CodeRabbit** reviews every PR into `dev` and `main` automatically (config in `.coderabbit.yaml`, which repeats the rules from the CLAUDE.md files that CI doesn't enforce). Resolve or answer its comments before merging. If it pauses after several pushes, comment `@coderabbitai review`. When a rule changes, update CLAUDE.md first, then `.coderabbit.yaml`.
- Parallel work: independent tasks can run in separate git worktrees (one agent per branch). Common splits are backend and frontend for the same spec, or implementation and tests. Before merging, run `/code-review` and reconcile any spec drift.
- Log notable AI usage in `docs/ai-workflow.md` as you go: which tool or agent, what it was asked, what was kept or changed, and why. The README's "AI-assisted development workflow" section is built from this log.

## 10. Testing and Definition of Done

A task is done when:

- the backend and frontend checks in their CLAUDE.md files pass (ruff, mypy, pytest / lint, tsc, vitest);
- new behaviour has tests: unit tests for metrics and validators, integration tests against real Postgres (testcontainers) for repositories and the pipeline, and Playwright for user-facing flows;
- extraction changes are checked against the eval set in `AI/evals/` (hand-verified figures per document), with accuracy reported in the PR;
- a schema change includes a reviewed Alembic migration and an updated ERD;
- an API change includes a regenerated `frontend/lib/api/schema.d.ts`;
- the relevant spec ACs are ticked, and `docs/assumptions.md` or `docs/validation.md` is updated if affected.

Never weaken, skip or delete a failing test to make CI pass. Fix the cause or flag it.

## 11. CI/CD and environments

- **Decision record:** ADR-0002, superseded in part by ADR-0007 and ADR-0009. Jenkins runs locally in Docker (`ci/jenkins/docker-compose.yml`), with a smee.io relay delivering GitHub webhooks. Because of the 21 Dec deadline it **stays local**; moving it to EC2 is post-submission work.
- **Jenkins setup:** a multibranch pipeline (GitHub Branch Source plugin) discovers branches and PRs through a GitHub webhook and reports each build to the PR as a GitHub status check. The controller is configured entirely in code (`ci/jenkins/`: Dockerfile, `plugins.txt`, `casc.yaml`), so it can be rebuilt from scratch. Nothing is configured by hand in the UI.
- **Pipeline:** a declarative `Jenkinsfile` at the repo root. Stages run in throwaway Docker agents (`agent { docker { image ... } }`) so builds are reproducible and match local. The controller has 0 executors. A permanent agent container runs these, using the host's Docker socket (ADR-0002 records the trade-off). Keep logic in versioned scripts (e.g. `ci/scripts/*.sh`) rather than long inline Groovy, so every stage can also be run locally.
- **CI on every PR and branch:** lint, type-check and tests for backend and frontend run as `parallel` stages, with a Postgres+pgvector sidecar for integration tests; then Docker image builds; then Playwright against the compose stack. Publish JUnit and coverage reports to Jenkins.
- **CD after merge to `main` (spec 003):** `ci/scripts/deploy.sh`, run by the founder, ships the `main` images to the EC2 instance, runs `docker compose up` there (Alembic migrations run on API start-up), and smoke-tests the live URL. `terraform apply` is separate and always needs explicit confirmation (§12).
- **Credentials:** the EC2 instance has an IAM instance role: no long-lived AWS keys on the box or in Jenkins. App secrets (`ANTHROPIC_API_KEY`, the JWT signing key, the database password) live in SSM Parameter Store as SecureStrings and are read at deploy time. Jenkins authenticates to GitHub as a GitHub App installed only on this repo, and reports builds as check runs. The App's private key and the webhook secret are the only credentials Jenkins stores. JCasC reads them from git-ignored files. Never use `echo` on credentials. In Pipeline steps, always use `withCredentials`. The GitHub plugins use the App credential directly for branch indexing and webhook validation.
- **Cost:** one lean EC2 instance (a t3.small with 2 GB swap, stopped during development and kept running from submission) plus S3 and ECR, under a monthly AWS Budget (default USD 25) that emails the founder (spec 003 AC-5).
- Environments are `local` (docker compose) and `prod`. Add `staging` only if time allows.

## 12. Security and cost guardrails

- Never commit secrets, `.env` files or source documents. Keep `.env.example` up to date.
- Least-privilege IAM: the EC2 instance role may only access its own S3 bucket, read its own SSM parameters, pull from its two ECR repositories, and use SSM Session Manager (ADR-0009).
- The Anthropic API key has a monthly spend limit set in the Anthropic Console, and is never logged, echoed or put in Linear.
- Log the model, tokens and duration for every LLM call. Never log full prompts that contain document text.
- Don't run large re-extractions or provision paid AWS resources without saying so first and estimating the cost.
- Infrastructure changes (`terraform apply`, deploys, deleting AWS resources) need explicit confirmation each time.

## 13. Commands

Run from the repo root in Bash (Git Bash on Windows) unless a `cd` is shown. The README Quickstart has the details.

```
cp .env.example .env && docker compose up -d --build --wait   # local stack: http://127.0.0.1:3000
docker compose down                  # stop, keep data (add -v to delete the database volume)
bash ci/scripts/backend-check.sh     # backend gate: ruff, mypy --strict, pytest (needs Docker)
bash ci/scripts/frontend-check.sh    # frontend gate: prettier, eslint, tsc, vitest
bash ci/scripts/e2e.sh               # compose stack + Playwright, then tears down (down -v)
cd backend && uv run pytest -m "not integration"   # fast backend tests, no Docker
cd backend && uv run pre-commit install            # install git hooks (once per clone)
cd frontend && pnpm gen:api          # regenerate lib/api/schema.d.ts (backend on :8000)
cd backend && uv run python -m app.cli ingest --catalog ../data-catalog.yaml --source ../data   # verify, store and register the corpus
docker compose -f ci/jenkins/docker-compose.yml up -d --build --wait   # local Jenkins: http://127.0.0.1:8080 (not while a build runs)
docker compose -f ci/jenkins/docker-compose.yml down                   # stop Jenkins; keeps jobs and history
docker compose -f ci/jenkins/docker-compose.yml logs -f controller     # or: agent, smee (webhook deliveries)
bash ci/scripts/check-plugin-pins.sh                                   # verify Jenkins plugin pins
```

CI operations (recovery, the CI bypass, disk pruning) are in `docs/runbooks/ci.md`.

Run pnpm from inside `frontend/`, never with `pnpm --dir frontend` from the root: corepack picks the pnpm version from the current directory's `package.json`.
