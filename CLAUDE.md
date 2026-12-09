# CLAUDE.md: Agentic 5-Year Financial Plan (demo company: Senus PLC)

This file is the root guide for AI-assisted work in this repo. It holds the rules that apply to every directory. `backend/CLAUDE.md` and `frontend/CLAUDE.md` add stack-specific conventions on top; when they disagree with this file, the more specific file wins for code in its directory.

Background reading, in order: `Project-Context.md` (the brief, distilled), `Assiduous_TechGradAssignment (December 2026).pdf` (the brief itself; gitignored), then the active sprint file in `sprints/`.

## 1. What we are building

The brief changed on **9 Dec 2026** (SEN-58). We are building an **agentic AI system** that turns an organisation's uploaded documents into a **5-year financial plan**. The plan is for Management, the Board, Equity Investors and Credit Providers. The system is **company-agnostic**. It is demonstrated on **Senus PLC**, whose documents are in `data/`; the second example company, BLK Global PLC, is attempted only if time allows.

AI agents run through six stages. **After each stage, a person reviews and adjusts the output and approves it before the next stage runs:**

1. **Ingestion.** Extract the financial data and narrative from every document.
2. **Drivers and assumptions.** Derive the model drivers: customers, pricing, costs, headcount, capex and working capital. Each driver cites its source.
3. **Historical statements.** A 3-year P&L, balance sheet and cash flow that tie and balance, as a 3-way integrated model with metrics and KPIs.
4. **5-year forecast.** Driven by the drivers, plus a **monthly budget for the current financial year** (FY2027).
5. **Scenarios.** Base, upside and downside cases, each with its cash runway and funding need.
6. **AI report.** A short PowerPoint deck (under 5 pages) on the key assumptions, the risks and how the scenarios differ.

A CFO or CEO logs in and can:

- upload documents;
- follow the agents as they work;
- review and override assumptions;
- switch between scenarios;
- export the model to Excel.

The assessors weigh the **agent architecture** and the engineering decisions as much as the product. That means how the agents are orchestrated, which tools they call, how their outputs are checked (the balance sheet balances, cash reconciles, every assumption cites a source), and where a person approves.

The deliverables are:

- a deployed URL on AWS;
- a public GitHub repo;
- a README covering the architecture, the agent design, the technologies, the AI-assisted workflow, the assumptions and how outputs were validated;
- a YouTube demo;
- an optional one-page write-up.

**Dates:** the interview is **Wed 23 Dec 2026**. Everything is submitted by **Tue 22 Dec**, and features freeze at the end of **Fri 18 Dec** (decided 9 Dec, SEN-58). Scope trade-offs are in §8.

## 2. Non-negotiable principles

1. **Provenance on every number.** Every extracted figure stores:
   - its source document;
   - its page;
   - the raw text snippet;
   - the extraction run ID;
   - the model ID;
   - a confidence score.

   A figure with no provenance doesn't go into the database.
2. **Every driver and assumption cites its source.** A driver cites the fact IDs or document page snippets it rests on. If it has no source, it is flagged `management judgement` and shown as such. A person's override records who made it, when, the old value and the reason.
3. **LLMs never do arithmetic.** Agents read, choose, justify and explain. Every statement, forecast, KPI, runway and funding figure is computed by pure, unit-tested Python functions, which agents call as tools.
4. **Validate before trusting.** Checks run at every stage, and their results are stored and shown, never silently dropped:
   - **Extracted statements:** subtotals sum, the balance sheet balances, the cash flow ties to balance-sheet cash, and a figure agrees across documents.
   - **The model:** the 3-way integrity checks hold in every historical and forecast period and in every scenario.
5. **A person approves each stage.** No stage starts until the previous stage's output has been approved, and every approval and override is logged.
6. **Grounded AI output.** The report and any agent narrative use only figures from the database or the model, and each claim cites what it relies on. If the data can't support a claim, the system says so.
7. **Show what we don't have.** If something isn't disclosed (for example monthly actuals or bookings), the UI says so, and the reason is recorded in `docs/assumptions.md`. We never invent historical data. Forecasts are explicit, driver-based assumptions.
8. **Everything is reproducible.** Prompts, schemas and model IDs are versioned. Every agent run is logged with its tool calls, tokens and cost.

## 3. Domain facts to keep in mind

- Currency is **EUR**. Store amounts as integer cents or `Decimal`, never floats. Record the unit each document reports in (€, €'000) and normalise on ingest.
- The financial year ends **30 June**. Periods are `FY2025` (to 30 Jun 2025), `H1 FY2026` (to 31 Dec 2025), `FY2026` (to 30 Jun 2026). The direct listing (Euronext Access+ Dublin) was on 22 Dec 2025.
- Senus PLC, Senus Limited and ADF Farm Solutions Limited are **one legal company** (Irish reg. no. 605800) under three successive names: it was renamed Senus Limited on 10 Dec 2025 and re-registered as Senus PLC on 17 Dec 2025. Its subsidiaries are ADF Farm Solutions (UK) Ltd and Loamin Ltd (acquired 14 Nov 2025). Each figure records its reporting entity and its basis (consolidated group or company-only). `data-catalog.yaml` maps the name on each document to the entity.
- Some releases exist in more than one version, and **file names mislead**: of the two FY2026 results notifications, `...VFINAL-APPROVED10092026` is the earlier, superseded one, and `...V25092026` replaced it. Decide version and status from content and date. Record them in `data-catalog.yaml` and follow its precedence rules: audited and final beats unaudited and preliminary, and any conflict is stored as a validation finding.
- **Four source PDFs are scans with no text layer**, including the FY2026 annual report and the FY2025 consolidated statements, so they need OCR or a vision model. **Four `.docx` files are actually PDFs.** Detect the format from the file's content, never from its extension (`data-catalog.yaml`).
- **Plan periods (Senus):**
  - historicals: **FY2024–FY2026** (the FY2026 audited annual report and the FY2025 accounts with their FY2024 comparatives);
  - the current financial year: **FY2027** (1 Jul 2026 to 30 Jun 2027), which gets the monthly budget;
  - the 5-year forecast: **FY2027–FY2031**.

  No document discloses monthly actuals, so monthly phasing is an assumption, recorded in `docs/assumptions.md`. Other organisations get their periods from their own documents, never hard-coded.
- Benchmarks from the brief: FY2025 revenue €836,991; 138 customer accounts; Senus 2030 target of ≥50% sales CAGR for 2026–2030.

## 4. Architecture (target)

```
            ┌──────────────── one EC2 instance, docker compose ─────────────────┐
            │  ┌──────────────┐          ┌─────────────────────┐                │
  CFO ─────►│  │ Caddy (TLS)  │────────► │ Next.js app (web)   │                │
   HTTPS    │  └──────────────┘          └──────────┬──────────┘                │
            │   only public ports                   │ server-side, OpenAPI      │
            │                                       ▼ (compose network only)    │
            │  ┌──────────────────────────────────────────────────┐            │
            │  │ FastAPI (api)  /auth /documents /plans /stages   │            │
            │  │                /drivers /scenarios /exports      │            │
            │  │  stage orchestrator on the in-process runner     │──► Anthropic API (Claude)
            │  │  agents: ingestion · drivers · scenarios · report│            │
            │  │  engines (pure Python): historicals · forecast · │            │
            │  │  scenarios · runway · Excel · PPTX               │            │
            │  └──────┬───────────────────────────────────────────┘            │
            │         ▼                                                         │
            │  ┌──────────────────────────────────────────┐                    │
            │  │ PostgreSQL 16 (db)                        │                    │
            │  │ documents, pages, facts(+source),         │                    │
            │  │ findings, plans, stage_runs, agent_events,│                    │
            │  │ drivers, overrides, model outputs         │                    │
            │  └──────────────────────────────────────────┘                    │
            └──────────────────────────────────────────────────────────────────┘
                              S3: raw source documents, nightly pg_dump backups
```

- **Hosting (ADR-0009):**
  - a single EC2 instance runs the same compose stack as local development, plus Caddy for TLS, provisioned with Terraform (ADR-0003);
  - only Caddy publishes ports; the browser reaches only Next.js, which calls FastAPI on the compose network (ADR-0004);
  - Postgres runs in a container, with a nightly `pg_dump` to S3.
- **Orchestration (ADR-0012):**
  - a plan is a sequence of `stage_runs`. Each stage runs on the in-process runner (ADR-0005), one at a time, and stops at `awaiting_review`;
  - approving a stage starts the next one;
  - each agent is a hand-written tool-use loop on the Anthropic Messages API (ADR-0010);
  - every tool call is written to `agent_events`, and the UI shows them as a live trace;
  - deterministic engines are tools, so the numbers come from code (§2.3).
- **Ingestion stage** (spec 004, trimmed 9 Dec): `ingest` (hash, store, register) → `parse` (text layer; Claude vision for scans) → `classify` → `extract` (schema-constrained; the model returns printed strings) → `normalise` and the provenance check (code) → `validate` (accounting and cross-document checks) → `load`.
- **Financial model** (spec 006, `backend/src/app/domain/model/`): pure Python on `Decimal`, with golden-value tests. It has four parts:
  - the historical statements builder;
  - the driver-based forecast (annual FY2027–FY2031, plus a monthly FY2027 budget);
  - the scenario runner;
  - runway and funding need.

  The Excel (`openpyxl`) and PowerPoint (`python-pptx`) exports render the model's values.
- **Architectural decisions** go in `docs/adr/NNNN-title.md`, following ADR-0001 and `docs/adr/README.md`:
  - Nygard format, one decision per file;
  - accepted ADRs are never edited; supersede them instead;
  - cite an ADR by its ID rather than restating its reasoning.

  The ADRs decided so far:
  - IaC: ADR-0003, Terraform;
  - auth: ADR-0004, app-managed JWT;
  - background jobs: ADR-0005, the in-process runner;
  - hosting and CD: ADR-0009, one EC2 instance;
  - LLM provider: ADR-0010, the Anthropic API;
  - agent orchestration and human gates: ADR-0012.

  ADR-0006 (embeddings) is withdrawn with the old Q&A scope.

## 5. Tech stack

| Layer         | Choice                                                                                   |
| ------------- | ---------------------------------------------------------------------------------------- |
| Frontend      | Next.js 15 (App Router), React 19, TypeScript strict, Tailwind, TanStack Query, Recharts or similar, pnpm |
| Backend       | Python 3.12, FastAPI, Pydantic v2, async SQLAlchemy 2.0 + asyncpg, Alembic, uv           |
| AI            | Anthropic API (Claude) for extraction, vision OCR of scans and the tool-using agents (ADR-0010, ADR-0012); no agent framework |
| Data          | PostgreSQL 16 (pgvector image, extension unused since 9 Dec; a container, locally and on EC2); S3 for documents and backups |
| Exports       | `openpyxl` (Excel model), `python-pptx` (AI report deck)                                 |
| Testing       | pytest (+ testcontainers for Postgres), Vitest + RTL + MSW, Playwright for E2E           |
| Quality       | ruff, mypy --strict, ESLint, tsc, pre-commit                                             |
| DevOps        | Docker, docker compose (local and prod), Jenkins CI (declarative `Jenkinsfile`, JCasC, Docker agents, runs locally), EC2 + Caddy, Terraform under `infra/`, deploy script `ci/scripts/deploy.sh` |
| Observability | structlog JSON logs → CloudWatch; LLM token and cost logging per call                    |

Claude model IDs (e.g. `claude-sonnet-5-5` for bulk extraction, `claude-opus-5-5` for hard pages and the planning agents, confirmed by the eval set) live in `Settings`, never in code. `ANTHROPIC_API_KEY` comes from `.env` locally and from SSM Parameter Store on EC2. Tests never call a real LLM; they use the fake `LLMClient` (see `backend/CLAUDE.md` §13).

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
  metrics.md              KPI, statement and forecast formulas
backend/                  FastAPI app, agents, extraction pipeline, financial model (see backend/CLAUDE.md)
frontend/                 Next.js app (see frontend/CLAUDE.md)
AI/                       prompt experiments, eval sets and notebooks (not production code)
infra/                    IaC for AWS
data/                     local source documents (gitignored; prod copies live in S3)
docker-compose.yml        Postgres, API (with the in-process stage runner), web; the same stack runs on EC2
Jenkinsfile               CI/CD pipeline (declarative)
ci/jenkins/               Jenkins controller image, plugins.txt, casc.yaml (JCasC), agent images
```

`data/` and `*.pdf` are gitignored. Code must never assume the documents are in the repo. Sources are loaded via a seed script (local folder → S3), and the document catalogue (path, SHA-256, real format, doc type, entity, basis, period, unit, audit status, version status and precedence rules) is committed to `data-catalog.yaml` so the corpus is reproducible.

## 7. Spec-driven workflow

No feature code is written without a spec. From spec 003 on, specs are **lean** (decided 3 Dec for the 21 Dec deadline, SEN-45): one file, `specs/NNN-<feature>/spec.md`, with three sections.

1. **Requirements:** user stories ("As a CFO, I want…"), numbered, testable acceptance criteria (`AC-1`, `AC-2`, …), and what is out of scope, including what is cut first if time runs short.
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

**Lighter routine until submission (decided 3 Dec, SEN-45):**

- the daily log is one line;
- the review is the outcome per item;
- the retro is three lines.

Sprint 4 closes after submission.

**The planned roadmap and how it shifted:**

- It shifted one sprint twice: at the Sprint 0 review (SEN-27) and at the Sprint 1 close (SEN-43).
- On **3 Dec** the old Sprints 3–8 were compressed into Sprints 3 and 4 (SEN-45).
- On **9 Dec** the brief changed to the agentic 5-year financial plan, and the interview was set for 23 Dec. Sprints 3 and 4 were re-planned around it (SEN-58).

| Sprint | Dates | Goal |
| ------ | ----- | ---- |
| 0 | 16–22 Nov | Foundations: repo scaffold, docker compose, test harnesses, pre-commit (spec 001, shipped) |
| 1 | 23–29 Nov | Decisions, CI and the corpus: ADRs, Jenkins CI (spec 002). Closed with the goal partly met (CI only) |
| 2 | 30 Nov–6 Dec | Re-plan, decide, close CI: document catalogue, spec 002 shipped, ADR-0003/0004/0005/0009/0010, Anthropic API smoke call, specs 003 and 004 approved |
| 3 | 7–13 Dec | Re-plan and the ingestion stage live. 9 Dec: re-plan; specs 005 and 006 drafted and approved. Then: spec 003 (live HTTPS URL by **Sat 12 Dec**); spec 004, trimmed (ingest, parse with vision OCR, extract, provenance checks, validate, load); the orchestrator and auth (005); historicals (006) |
| 4 | 14–20 Dec | The plan end to end: drivers agent and overrides (Mon 14); forecast and monthly budget (Tue 15); scenarios, runway and funding (Wed 16); Excel and PPTX (Thu 17); polish and E2E, **freeze at the end of Fri 18 Dec**; docs and README (Sat 19 to Sun 20) |
| — | Mon 21 to Tue 22 Dec | Demo recorded Mon 21. **Submit Tue 22.** No feature work |

**Cut order if we slip:**

1. the one-page write-up;
2. BLK Global as a second demo company;
3. live formulas in the Excel export (export values instead);
4. SSE (keep polling for the agent trace);
5. monthly seasonality (flat phasing, recorded in `docs/assumptions.md`);
6. Playwright on the deployed URL, replaced by a curl smoke test;
7. the stage-3 gap-explainer agent.

**Never cut:**

- provenance on figures and drivers;
- the balance-sheet and cash checks;
- the human approval gates;
- the deterministic engine;
- the live deploy;
- the Excel and PPTX exports.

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

- **Decision record:** ADR-0002, superseded in part by ADR-0007 and ADR-0009. Jenkins runs locally in Docker (`ci/jenkins/docker-compose.yml`), with a smee.io relay delivering GitHub webhooks. Because of the submission deadline it **stays local**; moving it to EC2 is post-submission work.
- **Jenkins setup:** a multibranch pipeline (GitHub Branch Source plugin) discovers branches and PRs through a GitHub webhook and reports each build to the PR as a GitHub status check. The controller is configured entirely in code (`ci/jenkins/`: Dockerfile, `plugins.txt`, `casc.yaml`), so it can be rebuilt from scratch. Nothing is configured by hand in the UI.
- **Pipeline:** a declarative `Jenkinsfile` at the repo root. Stages run in throwaway Docker agents (`agent { docker { image ... } }`) so builds are reproducible and match local. The controller has 0 executors. A permanent agent container runs these, using the host's Docker socket (ADR-0002 records the trade-off). Keep logic in versioned scripts (e.g. `ci/scripts/*.sh`) rather than long inline Groovy, so every stage can also be run locally.
- **CI on every PR and branch:** lint, type-check and tests for backend and frontend run as `parallel` stages, with a Postgres+pgvector sidecar for integration tests; then Docker image builds; then Playwright against the compose stack. Publish JUnit and coverage reports to Jenkins.
- **CD after merge to `main` (spec 003):** `ci/scripts/deploy.sh`, run by the founder, ships the `main` images to the EC2 instance, runs `docker compose up` there (Alembic migrations run on API start-up), and smoke-tests the live URL. `terraform apply` is separate and always needs explicit confirmation (§12).
- **Credentials:** the EC2 instance has an IAM instance role: no long-lived AWS keys on the box or in Jenkins. App secrets (`ANTHROPIC_API_KEY`, the JWT signing key, the database password) live in SSM Parameter Store as SecureStrings and are read at deploy time. Jenkins authenticates to GitHub as a GitHub App installed only on this repo, and reports builds as check runs. The App's private key and the webhook secret are the only credentials Jenkins stores. JCasC reads them from git-ignored files. Never use `echo` on credentials. In Pipeline steps, always use `withCredentials`. The GitHub plugins use the App credential directly for branch indexing and webhook validation.
- **Cost:** one small EC2 instance (about t3.medium) plus S3, under a billing alarm.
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
uv run python -m app.cli ingest ...  # load documents (TBD)
docker compose -f ci/jenkins/docker-compose.yml up -d --build --wait   # local Jenkins: http://127.0.0.1:8080 (not while a build runs)
docker compose -f ci/jenkins/docker-compose.yml down                   # stop Jenkins; keeps jobs and history
docker compose -f ci/jenkins/docker-compose.yml logs -f controller     # or: agent, smee (webhook deliveries)
bash ci/scripts/check-plugin-pins.sh                                   # verify Jenkins plugin pins
```

CI operations (recovery, the CI bypass, disk pruning) are in `docs/runbooks/ci.md`.

Run pnpm from inside `frontend/`, never with `pnpm --dir frontend` from the root: corepack picks the pnpm version from the current directory's `package.json`.
