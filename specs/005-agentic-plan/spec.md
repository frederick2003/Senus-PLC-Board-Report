# 005: Agentic plan (orchestration, agents, review gates, UI)

| | |
| --- | --- |
| **Status** | Draft, 9 Dec 2026 |
| **Sprint** | Approve Thu 10 Dec. Build: Sprint 3 (G1–G3, by Sun 13 Dec), then Sprint 4 (G4–G6, by Fri 18 Dec) |
| **Depends on** | 004, amended 9 Dec (ingestion as stage 1); 006 (the engines that stages 3–6 call); ADR-0004 (auth), ADR-0005 (runner), ADR-0010 (Anthropic API), ADR-0012 (orchestration, proposed) |
| **Unblocks** | Submission: the deployed app the demo walks through |
| **Linear** | 005 Agentic plan (Project to create on approval) |

## Requirements

### Context

The brief of 9 Dec (CLAUDE.md §1) asks for an **agentic system**. It builds a 5-year financial plan through six stages, and a person reviews and adjusts each stage before the next one runs. The assessors want to see:

- how the agents are orchestrated;
- which tools they call;
- how outputs are checked;
- where a person approves.

This spec covers:

- the **orchestrator**;
- the **agents**;
- **auth**;
- **document upload**;
- the **web app**.

Spec 006 owns the numbers: the historical statements, the forecast, scenarios, runway, and the Excel and PPTX rendering. ADR-0012 records the orchestration design: a hand-written tool-use loop, stages kept in Postgres, and human gates.

### User stories

- **US-1:** As a **CFO**, I want to log in, upload my company's documents and start a plan, so that I don't have to build the model by hand.
- **US-2:** As a **CFO**, I want to watch each agent work, step by step and tool by tool, so that I understand and trust what it did.
- **US-3:** As a **CFO**, I want to review each stage's output, correct it, and approve it before the next stage runs, so that the plan rests on numbers I stand over.
- **US-4:** As a **CFO**, I want every driver to show where it came from (a document, page and snippet, or "management judgement"), and to override it with a reason, so that the assumptions are auditable.
- **US-5:** As a **Board member or investor** (`board` role), I want to read the approved plan, switch scenarios and download the Excel model and the report, without being able to change anything.
- **US-6:** As an **assessor**, I want the agent architecture to be visible in the app and in the logs (stages, tools, checks, approvals, tokens and cost), so that I can judge its design.

### Acceptance criteria

**Auth and organisations**

- **AC-1:** Auth follows ADR-0004:
  - `POST /auth/login`, `POST /auth/logout` and `GET /auth/me`;
  - seeded users created with `python -m app.cli create-user`;
  - every endpoint except `/health` and `/auth/login` needs `CurrentUser`;
  - `admin` may upload, run, override and approve; `board` may only read (403 otherwise);
  - Next.js middleware redirects to `/login`.

  *Verify:* API tests per role; a Vitest test of the middleware redirect; Playwright login.
- **AC-2:** An `organisations` table holds each organisation's `name`, `currency`, `fy_end_month` and `created_by`. `documents` and `entities` gain an `organisation_id`. The Senus catalogue ingest (004 AC-1) creates the "Senus PLC" organisation. *Verify:* a migration test, and an ingest integration test.
- **AC-3:** **Upload.** `POST /organisations/{id}/documents` (multipart, `admin` only, up to 25 MB per file, PDF only, with the format sniffed from the bytes, 004 AC-2) does three things:
  - stores the file through the `DocumentStore`;
  - registers it (deduplicating on SHA-256);
  - classifies it with the LLM path (004 AC-4), which raises `classification_unverified`.

  A non-PDF gets a 415 with `unsupported_format`. *Verify:* API integration tests: a PDF, a duplicate, a `.docx` that is really a PDF, a real DOCX (415).

**Orchestration (ADR-0012)**

- **AC-4:** `POST /plans` (`admin`) creates a plan for an organisation, with six `stage_runs` in `pending`:
  1. `ingestion`;
  2. `drivers`;
  3. `historicals`;
  4. `forecast`;
  5. `scenarios`;
  6. `report`.

  `GET /plans/{id}` returns each stage's status, timings, tokens and cost, approver and approval time. *Verify:* API tests.
- **AC-5:** **Gates.**
  - `POST /plans/{id}/stages/{stage}/run` is accepted only when every earlier stage is `approved`. Otherwise it returns 409, naming the blocking stage.
  - A stage runs on the ADR-0005 runner, one at a time under the advisory lock, and ends in `awaiting_review` or `failed`.
  - `POST …/approve` (`admin`) is accepted only from `awaiting_review`, records `approved_by` and `approved_at`, and **starts the next stage automatically**.
  - Re-running a stage creates a new attempt and resets every later stage to `pending`; their outputs are kept as history but are no longer current.

  *Verify:* an integration test of the state machine covering each transition and each 409.
- **AC-6:** **The agent trace.**
  - **What is recorded:** every model turn and tool call writes an `agent_events` row with:
    - the stage run;
    - `seq`;
    - `kind`: `model_turn`, `tool_call`, `tool_result`, `check`, `error` or `note`;
    - the tool name;
    - a summary of at most 300 characters;
    - a JSON payload of argument and result **metadata**: IDs, codes, counts and statuses, **never document text**, CLAUDE.md §12;
    - tokens and `duration_ms`.
  - **How it is read:** `GET …/events?after=<seq>` returns the new events, and the UI polls it every 1.5 s while a stage is running.

  *Verify:* a unit test that no payload contains page text (a fixture page holds a sentinel string); an API test of the `after` cursor.
- **AC-7:** **The agent loop.**
  - **The library:** `app/agents/loop.py` runs a tool-use loop over `LLMClient.converse(messages, tools)`, implemented by `AnthropicLLMClient` (Messages API with tools) and the fake client (which replays recorded turns).
  - **Tool calls:** every tool is a typed Python function with a Pydantic input model. A validation error, or a rule the tool rejects, goes back to the model as `tool_result` with `is_error: true`, and the run continues.
  - **Limits:**
    - the loop stops at `end_turn`, or fails the stage at `AGENT_MAX_STEPS` (settings, default 40);
    - a `refusal` or `max_tokens` stop fails the stage, with the error stored.
  - **Totals:** tokens and cost are summed onto the stage run.

  *Verify:* unit tests with the fake client: a happy path, a tool error that the agent corrects, the step cap, a refusal.

**The agents**

- **AC-8:** **Stage 1, the Ingestion agent.**
  - **Tools:** `list_documents`, `read_page`, `ocr_page`, `record_figure` and `record_narrative`, wrapping the 004 stages.
  - **`record_figure`** applies the 004 checks: AC-6 parsing, and AC-7 checks 1–3 and 5. It returns either the created fact ID or the finding.
  - **`record_narrative`** stores a page-cited excerpt (at most 600 characters, with the snippet checked to occur on the page) under a topic:
    - `strategy`;
    - `customers`;
    - `pricing`;
    - `headcount`;
    - `costs`;
    - `capex`;
    - `funding`;
    - `risks`;
    - `guidance`.
  - **When the agent finishes:** code runs the 004 `validate` and `load` steps.
  - **The stage output:** fact counts, findings by severity, and the narrative count per topic.

  *Verify:* an integration test with the fake client on a fixture PDF; the real corpus run (004 AC-15).
- **AC-9:** **Stage 2, the Drivers agent.**
  - **Tools:** `query_facts` (by line item, period or document), `search_narrative` (by topic and keyword), `get_kpis` (from 006's historicals module, computed from the facts) and `propose_driver`.
  - **What `propose_driver` takes:** a driver `code` from 006's driver list, values per forecast year (or one value), the unit, a rationale, and `citations`. Each citation is a fact ID or a `{document_id, page_no, snippet}` whose snippet occurs on that page.
  - **What code refuses:**
    - a driver with no valid citation, unless it is marked `basis: management_judgement` with a rationale;
    - a value outside the driver's plausible range in 006, which is refused with the range.
  - **What the stage must cover:** every **required** driver in 006. A missing one fails the stage with the codes missing.

  *Verify:* unit tests per refusal rule; an integration test with recorded turns.
- **AC-10:** **Stage 5, the Scenario agent.**
  - **Input:** the approved base drivers and narrative (`risks`, `guidance`).
  - **What it proposes:** `upside` and `downside` as driver **adjustments** (multiplicative or additive, per driver), each with a rationale. It may cite narrative.
  - **Tools:** `run_scenario`, which calls 006's engine and returns the summary metrics, and `compare_scenarios`.
  - **The stage output:** three scenarios, each with its summary, runway and funding need, all computed by 006.

  *Verify:* integration test with recorded turns; a test that the agent can't set an absolute model output (only driver adjustments exist as tool inputs).
- **AC-11:** **Stage 6, the Report agent.**
  - **What it writes:** the text of 4 slides through `render_report`. Each slide has a title, up to 5 bullets, and the IDs of the figures it uses, taken from `get_model_summary`.
  - **The number check (code):** every numeric token in the text must equal a summary figure in its displayed format (for example `€1.2m`, `18 months`, `42%`). Otherwise the call is rejected with the offending tokens.
  - **The file:** 006 renders the `.pptx`.

  *Verify:* unit tests of the number check (pass, a wrong number, an invented number).
- **AC-12:** **Stages 3 and 4 have no agent:**
  - stage 3 runs 006's historicals builder and its checks. If a check fails, one `explain_gap` LLM call writes a cited explanation (this is cut 7 in the CLAUDE.md §8 cut order);
  - stage 4 runs 006's forecast engine.

  Both stages still emit `agent_events` (`kind: check`), so the trace shows what ran. *Verify:* integration tests.

**Review and override**

- **AC-13:** **Overrides.** `PATCH /plans/{id}/drivers/{driver_id}` and `PATCH /plans/{id}/facts/{fact_id}` (`admin`, only while that stage is `awaiting_review`) take a new value and a **required reason**. Each one:
  - writes an `overrides` row: the target, the old value, the new value, the user, the reason and the time;
  - updates the current value;
  - marks the item `source: override`, keeping the original citation visible.

  Re-approving uses the overridden values. Approved stages are read-only, and changing one means re-running it (AC-5). *Verify:* API tests: no reason gives 422; editing an approved stage gives 409; `board` gives 403.
- **AC-14:** **Provenance in the UI.** Every fact and driver shows its source on hover or click: the document title, page and snippet, or a "Management judgement" badge, or "Overridden by X: reason". The Ingestion review lists the findings, with their severity and the facts they involve. *Verify:* Vitest component tests; Playwright.

**The web app**

- **AC-15:** **Pages.**
  - `/login`;
  - `/` (organisations, and plans per organisation);
  - `/organisations/[id]` (documents table, upload dropzone, "Start plan");
  - `/plans/[id]`, with:
    - a **stage stepper** (six stages, each with status and approver);
    - the **review panel** for the selected stage;
    - the **live agent trace** (events streaming in, tool name, summary, tokens);
    - the **Approve** and **Re-run** buttons (`admin` only);
    - the **scenario switcher** and the **export buttons** (Excel, PPTX) once their stages are approved.

  Every review panel shows the stage's **check badges** (passed, failed, not run).

  *Verify:* Vitest with MSW for each panel; one Playwright happy path (AC-16).
- **AC-16:** **End to end** (Playwright, against the compose stack with the fake LLM client):
  1. log in;
  2. upload a fixture PDF;
  3. start a plan;
  4. approve stages 1 to 6, overriding one driver with a reason in stage 2;
  5. see the forecast change;
  6. switch to the downside scenario;
  7. download the `.xlsx` and the `.pptx`.

  *Verify:* the `e2e.sh` stage in Jenkins.

### Out of scope, and what is cut first

- **Out of scope:**
  - multi-user editing;
  - sign-up and password reset;
  - SSE and websockets (polling is enough);
  - chat or Q&A;
  - parallel stages;
  - editing narrative excerpts;
  - BLK Global (a stretch, using the same upload flow).
- **Cut first, in this order** (CLAUDE.md §8):
  1. SSE, which is already out: keep polling;
  2. `explain_gap` in stage 3 (show the failed checks without an explanation);
  3. the fact override (keep the driver override);
  4. Playwright on the live URL (a curl smoke test instead).
- **Never cut:**
  - the gates;
  - the driver citations and override log;
  - the agent trace;
  - auth.

## Design

### 1. Flow

```mermaid
stateDiagram-v2
  [*] --> pending
  pending --> running: run (all earlier stages approved)
  running --> awaiting_review: agent end_turn + checks stored
  running --> failed: error / step cap / refusal
  failed --> running: re-run
  awaiting_review --> awaiting_review: override (reason required)
  awaiting_review --> approved: approve (admin)
  awaiting_review --> running: re-run
  approved --> running: re-run (later stages reset to pending)
  approved --> [*]
```

Approving stage *n* enqueues stage *n+1* on the runner. The plan is `complete` when the report is approved.

### 2. Data model (migration `0003_plan_orchestration`)

```mermaid
erDiagram
  organisations ||--o{ documents : owns
  organisations ||--o{ entities : has
  organisations ||--o{ plans : has
  users ||--o{ plans : created
  plans ||--o{ stage_runs : has
  stage_runs ||--o{ agent_events : logs
  plans ||--o{ drivers : has
  stage_runs ||--o{ drivers : proposed
  plans ||--o{ overrides : audits
  document_pages ||--o{ narrative_excerpts : cites

  organisations { uuid id PK; text name; text currency; int fy_end_month; uuid created_by FK }
  users { uuid id PK; text email UK; text display_name; text password_hash; text role; timestamptz created_at }
  plans { uuid id PK; uuid organisation_id FK; text name; text status; uuid created_by FK; timestamptz created_at }
  stage_runs { uuid id PK; uuid plan_id FK; text stage; int attempt; bool is_current; text status; timestamptz started_at; timestamptz finished_at; uuid approved_by FK; timestamptz approved_at; jsonb output; jsonb checks; text error; int input_tokens; int output_tokens; numeric cost_usd }
  agent_events { bigint id PK; uuid stage_run_id FK; int seq; text kind; text tool; text summary; jsonb payload; int input_tokens; int output_tokens; int duration_ms; timestamptz created_at }
  narrative_excerpts { uuid id PK; uuid document_id FK; int page_no; uuid stage_run_id FK; text topic; text excerpt }
  drivers { uuid id PK; uuid plan_id FK; uuid stage_run_id FK; text scenario; text code; jsonb values; text unit; text basis; text rationale; jsonb citations; text source }
  overrides { uuid id PK; uuid plan_id FK; uuid stage_run_id FK; text target_type; uuid target_id; jsonb old_value; jsonb new_value; text reason; uuid user_id FK; timestamptz created_at }
```

- **`stage_runs`:**
  - **Uniqueness:** unique on `(plan_id, stage, attempt)`; a partial unique index on `(plan_id, stage) WHERE is_current`.
  - **Closed sets:** `stage` and `status` are checked against their values.
- **`drivers`:**
  - **`values`:** maps a period to a `Decimal` stored as a string, for example `{"FY2027": "1.25", …}`. For monthly phasing it maps a month to a weight.
  - **`basis`:** `sourced` or `management_judgement`. A check requires `citations` to be non-empty when `basis = sourced`.
  - **`source`:** `agent` or `override`.
  - **`scenario`:** `base`, `upside` or `downside`. Upside and downside drivers are stored **fully resolved**: the base value with the agent's adjustment applied by code.
- **`narrative_excerpts`:** `(document_id, page_no)` references `document_pages` (provenance enforced by the database, as in 004).
- **`agent_events`:** `seq` is unique per stage run.
- **`facts`:** gains `source` (`extracted` or `override`) and keeps its provenance columns.
- **Model outputs** are 006's tables.

### 3. API (all under `CurrentUser`; `admin` marks writes)

| Method and path | Purpose |
| --- | --- |
| `POST /auth/login`, `POST /auth/logout`, `GET /auth/me` | ADR-0004 |
| `GET /organisations`, `POST /organisations` (admin) | List or create an organisation |
| `GET /organisations/{id}/documents`, `POST …/documents` (admin, multipart) | Documents and upload (AC-3) |
| `POST /plans` (admin), `GET /plans?organisation_id=`, `GET /plans/{id}` | Plans and stage summary |
| `POST /plans/{id}/stages/{stage}/run` (admin), `POST …/approve` (admin) | Gates (AC-5) |
| `GET /plans/{id}/stages/{stage}` | The current attempt's output and checks |
| `GET /plans/{id}/stages/{stage}/events?after=` | Agent trace (AC-6) |
| `GET /plans/{id}/facts`, `GET /plans/{id}/findings` | Ingestion review |
| `GET /plans/{id}/drivers?scenario=`, `PATCH /plans/{id}/drivers/{driver_id}` (admin) | Drivers and override (AC-13) |
| `PATCH /plans/{id}/facts/{fact_id}` (admin) | Fact override (AC-13) |
| `GET /plans/{id}/model?scenario=&granularity=annual\|monthly` | 006 model output |
| `GET /plans/{id}/export.xlsx`, `GET /plans/{id}/report.pptx` | 006 exports |

Errors use the project's error envelope (backend/CLAUDE.md). The cases:

- **401:** no valid session;
- **403:** wrong role;
- **404:** no such plan, stage or item;
- **409:** a gate is violated;
- **415:** unsupported format;
- **422:** invalid input, or an override with no reason.

### 4. Agents and prompts

- **Where the code lives:** `app/agents/{loop.py, tools/, ingestion.py, drivers.py, scenarios.py, report.py}`, with prompts in `app/llm/prompts/` as versioned constants (`DRIVERS_PROMPT_VERSION = "1"`).
- **Caching:** the system prompt and tool schemas come first, so prompt caching applies.
- **Models:**
  - Ingestion uses `LLM_EXTRACTION_MODEL`;
  - Drivers, Scenarios and Report use `LLM_REASONING_MODEL`.
- **Context passed to each agent:**
  - only IDs and short records (facts as line item, period, value, ID; excerpts as topic, text, ID);
  - page text only through `read_page`;
  - the drivers agent never sees whole documents.
- **The fake client:** `FakeLLMClient` replays turn fixtures in `tests/fixtures/agents/*.json`. A `--record` helper captures real turns for fixtures, with the document text replaced by fixture text.

### 5. UI sketch (`/plans/[id]`)

```
┌ Senus PLC · FY2027 plan ─────────────────── [Scenario: Base ▾] [Excel] [PPTX] ┐
│ ① Ingestion ✓ approved (FH 10:42)  │  Drivers: review                         │
│ ② Drivers ● awaiting review         │  ┌──────────────┬───────┬──────┬───────┐│
│ ③ Historicals ○                     │  │ Driver       │ FY27  │ Basis│Source ││
│ ④ Forecast ○                        │  │ Customer gr. │ 35%   │ src  │ p.4 ⓘ ││
│ ⑤ Scenarios ○                       │  │ ARPA €       │ 7,100 │ src  │ fact ⓘ││
│ ⑥ Report ○                          │  │ Headcount    │ 14    │ judg.│  ✎    ││
│                                     │  └──────────────┴───────┴──────┴───────┘│
│                                     │  Checks: ✓ all required drivers ✓ ranges │
│                                     │  [Re-run]                     [Approve →]│
├─────────────────────────────────────┴──────────────────────────────────────────┤
│ Agent trace  ▸ 10:44:02 tool_call query_facts(turnover, FY2024–26) → 3 facts   │
│              ▸ 10:44:05 tool_call propose_driver(customer_growth) ✓            │
│              ▸ 10:44:06 tool_result propose_driver(arpa) ✗ no citation → retry │
└────────────────────────────────────────────────────────────────────────────────┘
```

- **New frontend dependencies:** TanStack Query (polling), Recharts (charts), and `react-hook-form` with zod (the override dialog).
- **Polling stops** when a stage leaves `running`.

### 6. Test plan

- **Unit:**
  - the gate state machine;
  - the agent loop with the fake client;
  - each tool's refusal rules;
  - the report number check;
  - that no document text reaches an event.
- **Integration** (testcontainers):
  - the migration;
  - API per role;
  - a plan through all six stages with recorded fake turns and 006's engines;
  - re-run resets.
- **Frontend:**
  - Vitest with MSW per panel, the stepper and the trace;
  - Playwright for AC-16.
- **Real-LLM runs** (founder-run, never in CI): the Senus corpus through stages 1, 2, 5 and 6. The cost is estimated first (CLAUDE.md §12) and recorded in `docs/validation.md`.

## Tasks

The groups are Linear issues `[S3]` or `[S4] 005 G<k>`.

### G1: Auth, organisations, upload (AC-1 to AC-3): Fri 11 Dec

- [ ] T1 Migration `0003_plan_orchestration`: `users`, `organisations`, the `organisation_id` columns, and the plan tables. *Test:* upgrade and downgrade; the ORM matches.
- [ ] T2 Auth (ADR-0004): login, logout, me, `CurrentUser`, roles, the `create-user` CLI, rate limit; Next.js login page and middleware. *Test:* AC-1.
- [ ] T3 Organisations and the upload endpoint, with the 004 classify path. *Test:* AC-3.

### G2: Orchestrator and agent loop (AC-4 to AC-7): Sat 12 Dec

- [ ] T4 The plan and stage state machine, the run and approve endpoints, and auto-start of the next stage on the ADR-0005 runner. *Test:* AC-5.
- [ ] T5 `agent_events` and the events endpoint; `LLMClient.converse` in the Anthropic client and the fake client; `agents/loop.py`. *Test:* AC-6, AC-7.

### G3: Ingestion stage and the plan shell (AC-8, AC-14, AC-15 shell): Sun 13 Dec

- [ ] T6 Ingestion agent tools over 004, and `record_narrative`. *Test:* AC-8.
- [ ] T7 The `/plans/[id]` shell (stepper, trace, approve and re-run) and the Ingestion review panel (facts with sources, findings). *Test:* Vitest.

### G4: Drivers agent and overrides (AC-9, AC-13): Mon 14 Dec

- [ ] T8 Drivers agent and tools, citation and range rules. *Test:* AC-9.
- [ ] T9 The override endpoints and the `overrides` log; the Drivers review panel with source popovers and the override dialog. *Test:* AC-13, AC-14.

### G5: Scenario and Report agents, model panels (AC-10 to AC-12, AC-15): Wed 16 to Thu 17 Dec

- [ ] T10 Stages 3 and 4 wired to 006 (with `explain_gap`); the Historicals and Forecast panels. *Test:* AC-12.
- [ ] T11 Scenario agent, the switcher and the cash and runway chart. *Test:* AC-10.
- [ ] T12 Report agent with the number check; the report panel and export buttons. *Test:* AC-11.

### G6: End to end and polish (AC-16): Fri 18 Dec

- [ ] T13 The Playwright happy path; empty, loading and error states; the deploy. *Test:* AC-16.
- [ ] T14 **Founder:** a real-LLM run on the Senus corpus through every stage, approving each with a review. Record the costs and findings in `docs/validation.md`.

## Verification

_Filled in as the ACs are met: AC → evidence._
