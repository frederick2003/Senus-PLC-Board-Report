# 004: Extraction pipeline

| | |
| --- | --- |
| **Status** | In review (draft 3 Dec 2026) |
| **Sprint** | Approve in 2; build in 3 (corpus extracted by **Fri 11 Dec**) |
| **Depends on** | 001 (shipped); C-1 `data-catalog.yaml` (done); ADR-0005, ADR-0010 (accepted); an Anthropic API key (SEN-28) |
| **Unblocks** | 005 (metrics, API and dashboard read these facts); 006 (commentary cites these fact IDs) |
| **Linear** | [004 Extraction pipeline](https://linear.app/myzentry/project/004-extraction-pipeline-4f07c94e3be4) |

## Requirements

### Context

This is the part the assessors weigh most (CLAUDE.md §1): source documents → a structured, validated database that every Board Report figure is traced back to. It merges what the old roadmap split into "ingestion and parsing" and "extraction and validation" (re-plan, SEN-45).

What the corpus looks like (`data-catalog.yaml`, C-1):

- **18 documents, all PDFs, 253 pages.** Four `.docx` files are really PDFs; no real DOCX exists.
- **Four scans have no text layer:**
  - the FY2026 annual report (31 pages);
  - the FY2025 consolidated statements (23 pages);
  - the re-registration balance sheet (14 pages);
  - the constitution (76 pages, with no financial data, so it isn't OCR'd).
- **Financial data:** primary statements in 5 documents and headline figures in 4. The rest are notices.
- **One company under three names** (Senus PLC, Senus Limited, ADF Farm Solutions Limited), so each figure records its entity and basis.
- **Units:** tables in whole euro; press-release highlights rounded to €k and €m; signs printed as brackets in some documents and as positive costs in others.
- **Precedence rules 1–4:** duplicates are ingested once; versions are judged by content; audited and final beats preliminary; a disagreement is a finding, never silently resolved.

The decisions this builds on:

- **ADR-0005:** an in-process runner; one run at a time through a Postgres advisory lock; recovery under the lock; fenced `load`.
- **ADR-0010:** the Anthropic API; structured outputs through `messages.parse(output_format=Model)`; no server-side fallback; the serving model recorded; provenance from page and snippet fields checked in code.
- **CLAUDE.md §2:** provenance on every number; LLMs never compute; validate before trusting; reproducible runs.

### User stories

- **US-1:** As the **founder**, I want one command to load the whole corpus into Postgres, with every figure traced to its document, page and printed text, so that I can stand over every number in the Board Report.
- **US-2:** As a **Board member**, I want disagreements between documents and failed accounting checks recorded as findings, not hidden, so that I can trust what is shown and see what isn't certain.
- **US-3:** As an **assessor**, I want each run logged with its models, prompt versions, tokens and cost, and an accuracy score against hand-checked figures, so that I can judge the pipeline's quality and reproducibility.
- **US-4:** As the **founder**, I want extraction to run in the background from the CLI or an upload, one run at a time, with interrupted runs visible, so that a crash or deploy never leaves silent half-loaded data.

### Acceptance criteria

**Ingest and parse**

- **AC-1:** `python -m app.cli ingest --catalog data-catalog.yaml --source data/` registers every catalogued document. It verifies each file's SHA-256 against the catalogue and refuses a mismatch (exit non-zero, naming the file). It skips listed duplicates (precedence rule 1) and stores each original through the `DocumentStore`: the local filesystem in dev and tests, S3 `documents/<sha256>.pdf` in prod. Re-running changes nothing. *Verify:* integration tests (a mismatch, a duplicate, idempotency), plus the run's output on the real corpus.
- **AC-2:** The format is decided from the file's bytes, never its extension: a `.docx` that is a PDF is parsed as a PDF, and anything that isn't a PDF is rejected with `unsupported_format`. *Verify:* unit tests with fixture bytes.
- **AC-3:** Each page of a text-layer PDF is stored in `document_pages` with `text_source = text_layer`. Each page of a scan with `financial_data ≠ none` is transcribed by Claude vision and stored with `text_source = vision_ocr`, with the OCR's run, model and prompt version. *Verify:* integration test with fake `LLMClient` output; on the real corpus, page counts match the catalogue.

**Extract**

- **AC-4:** Classification comes from the catalogue for catalogued documents (deterministic, no LLM). An uploaded document not in the catalogue is classified by a schema-constrained call, stored with its confidence, and raises a `classification_unverified` finding. *Verify:* unit and integration tests.
- **AC-5:** Extraction returns, for each figure, the following fields, validated against the Pydantic schema: `line_item` (from the canonical list, or `other` with its printed label), `period`, `entity` and `basis` (as printed), `label_as_printed` (the row label exactly as printed), `period_as_printed` (the column or heading text that names the period, e.g. `30 June 2025` or `6 months to 31 Dec 2025`), `value_as_printed` (the exact characters), `scale_as_printed` (`units`, `thousands` or `millions`), `page`, `snippet` (verbatim) and `confidence`. **The model never returns a computed or converted number.** *Verify:* the schema in `app/llm/schemas/`; a prompt review checklist in the PR; a test that the schema has no numeric value field.
- **AC-6:** **Code**, not the model, turns `value_as_printed` and `scale_as_printed` into an exact `Decimal` amount in EUR. Brackets and a leading minus are negative; thousands separators are removed; scale is applied by multiplying with `Decimal`. A string it can't parse becomes a `value_unparseable` finding and no fact. *Verify:* table-driven unit tests covering `(1,234)`, `1.2m`, `€836,991`, `836,991`, `-`, `nil` and `€0.8m`.
- **AC-7:** **The provenance check.** A figure is loaded as a fact only if **all four** of these hold (text compared whitespace- and case-normalised):
  1. its `snippet` occurs on its `page`;
  2. `value_as_printed` equals a **complete numeric token** in the snippet, including its brackets or sign, so `(100)` can never be loaded as `100`;
  3. `label_as_printed` occurs within the snippet, so the number is tied to its row;
  4. **The line item is decided in code, not by the model.** `label_as_printed` (normalised) must appear in the reviewed **label table** (`app/domain/line_item_labels.yaml`: printed labels → `line_item`), and map to the `line_item` the model proposed. An unknown label, or one mapped elsewhere (`assets` proposed as `revenue`), fails. The founder extends the table by reviewing `label_unmapped` findings; each addition is a reviewed commit;
  5. `period_as_printed` occurs on the page **and** maps to the figure's `period` through a deterministic table in code (period-end dates and phrases → `FY2025`, `H1 FY2026`, `FY2026`).

  **Known limit (stated, not hidden):** flattened PDF text doesn't reliably keep table columns, so code can't prove that a period heading belongs to the value's *column*. A value read from the wrong column is caught indirectly: the accounting checks (AC-8) fail for the period, and the cross-document checks (AC-9) compare each year's figures with the next year's printed comparatives. The eval (AC-14) measures how often it happens. `docs/assumptions.md` records this. A figure that fails any check becomes a finding (`provenance_unverified`, or `label_unmapped` for check 4), keeping the candidate and the failed check in its details, and no fact is created. *Verify:* unit tests per check: a match; wrong page; invented snippet; value only a substring (`(100)` vs `100`); label not in snippet; `assets` proposed as `revenue`; unknown label; period text missing; period text mapping to a different period.

**Validate**

- **AC-8:** The accounting checks run on every document and period loaded, and store a finding (with the fact IDs used) when a check fails beyond a tolerance. The tolerance is the **sum of each operand's rounding uncertainty**: half its printed rounding unit (€0.50 for whole euro, €500 for €'000, €50,000 for €0.1m). A statement whose rounded parts don't add up, but whose true values do, is therefore never flagged. The checks are:
  - total assets = total liabilities + equity;
  - statement subtotals (gross profit, operating profit, profit before tax, net current assets, net assets);
  - opening cash + net movement = closing cash;
  - cash-flow closing cash = balance-sheet cash.

  Checks that pass are recorded as `passed` too, so the UI can show what was checked. *Verify:* unit tests per check with golden fixtures, plus the findings list for the real corpus in `docs/validation.md`.
- **AC-9:** **Cross-document checks and precedence.** Distinct facts with the same `(line_item, period, entity, basis)`, **whether from different documents or the same one** (e.g. a press release's highlights against its own tables), are compared within the sum of both facts' rounding uncertainty (as in AC-8). Facts with `line_item = other` are **never compared, never preferred, and never used by metrics**. They're kept, with their printed label, as provenance for review, and reported in the eval as unmapped. A disagreement is a `cross_document_conflict` finding naming both facts (rule 4). Exactly one fact per key is marked `is_preferred`, by rules 2 and 3: final over superseded; audited over unaudited; primary statements over summary figures; then the most precise unit. *Verify:* unit tests per rule; on the corpus, the H1 press release is checked against itself, the FY2026 prelim against the FY2026 annual report, and the FY2025 figures against the Information Document and the prelim comparatives.

**Load and runs**

- **AC-10:** Each run is an `extraction_runs` row with status, trigger, owner, timings, input SHA-256, prompt and schema versions, the serving model of every call, and token and cost totals. `load` writes facts, findings and `succeeded` in **one transaction**, fenced on the run's status and owner (ADR-0005). It replaces that document's earlier facts and findings, so a re-run never duplicates them. *Verify:* integration tests: a re-run with no duplicates; a run whose row was set to `interrupted` writes nothing.
- **AC-11:** **One run at a time across the API and CLI** (a Postgres advisory lock). A second CLI run is refused with a message naming the active run. A second API run waits as `queued`. Recovery under the lock marks other `running` rows `interrupted`. The API's start-up recovery also marks `queued` rows left by a previous process. *Verify:* integration tests with two connections.
- **AC-12:** Every LLM call logs `model` (the serving model), `input_tokens`, `output_tokens`, `cache_read_input_tokens` and `duration_ms`, and never logs prompt or document text. A `refusal` or `max_tokens` stop fails that step as a stored error. *Verify:* unit tests on `AnthropicLLMClient` with a stubbed SDK transport; a log assertion that no page text appears.
- **AC-13:** *(Moved to spec 005.)* The read endpoints for documents, runs, facts and findings ship in 005, behind `CurrentUser` (ADR-0004, backend/CLAUDE.md). That way nothing is exposed before auth exists. In 004, the founder inspects results with `python -m app.cli report --run <id>`, which prints the run, fact counts by document and the findings. *Verify:* CLI output in the PR.

**Quality**

- **AC-14:** **An eval set** in `AI/evals/extraction/golden.yaml` holds hand-checked figures for the five primary-statement documents, at least 15 figures each: revenue, gross profit, operating profit, profit or loss, cash, total assets, net assets, and the key cash-flow lines. `python -m app.cli eval` reports, per document and overall:
  - recall: golden figures found;
  - exact-value accuracy: of those found, how many have the right value;
  - provenance pass rate.

  The founder confirms every golden value against the source. *Verify:* the eval report committed to `docs/validation.md`; the PR reports the numbers (CLAUDE.md §10).
- **AC-15:** **The full corpus run.** Before it runs, `--dry-run` prints a cost estimate from token counting, and the founder confirms it (CLAUDE.md §12). Afterwards, the run's actual cost and the findings summary are recorded in `docs/validation.md`. The FY2025 revenue fact equals the brief's €836,991 (`is_preferred`, consolidated, FY2025). *Verify:* the run log and the eval report.

### Out of scope, and what is cut first

- **Out of scope:**
  - The `embed` stage and chunks (spec 006).
  - **All HTTP endpoints.** The upload endpoint `POST /documents` and the read endpoints for documents, runs, facts and findings need auth (ADR-0004), so they land in **spec 005**. 004 provides the service functions and runner they will call, plus CLI commands.
  - Metrics (005).
  - Editing or approving findings in the UI.
  - Real DOCX parsing (no real DOCX in the corpus; rejected by AC-2).
- **Cut first if 004 runs late:**
  1. The `classification_unverified` LLM path (AC-4); uploads of uncatalogued documents wait for 005.
  2. Cross-document checks beyond the three pairs named in AC-9.
  3. The re-registration balance sheet (a 14-page scan); it's extracted last.
  4. Batch API runs (normal calls only).

  **Never cut:** AC-6, AC-7, AC-8 and AC-10, which carry provenance, deterministic numbers and validation.

### Decisions in this spec

- **Every figure is extracted from page text, including from scans.** Scans are first transcribed page by page into text (with tables as Markdown) by Claude vision (AC-3). Extraction then works the same way for every document, and the provenance check (AC-7) has a page text to check against. The transcript is stored, so a reviewer can see exactly what the model read.
- **The model returns printed strings; code does all numeric conversion** (AC-5, AC-6). That includes scale (€'000) and sign, which is a stricter reading of "LLMs never do arithmetic".
- **Canonical line items:** a fixed list (about 40 codes across the income statement, balance sheet, cash flow and KPIs, e.g. `customer_accounts`) in `app/domain/line_items.py`. The model must choose from it or return `other`, so metrics in 005 can rely on stable codes. The list is reviewed with this spec (Design §3).

## Design

### 1. Pipeline

```mermaid
flowchart LR
  A[ingest<br/>hash check · store · register] --> B[parse<br/>text layer per page]
  B -->|text_layer false & has data| C[ocr<br/>Claude vision → page text]
  B --> D[classify<br/>catalogue, or LLM for uploads]
  C --> D
  D --> E[extract<br/>schema-constrained, per statement]
  E --> F[normalise + provenance check<br/>code only]
  F --> G[validate<br/>identities · cross-doc · precedence]
  G --> H[load<br/>one fenced transaction]
```

Each stage is a named function in `app/services/extraction/` (`ingest.py`, `parse.py`, `ocr.py`, `classify.py`, `extract.py`, `normalise.py`, `validate.py`, `precedence.py`, `load.py`) taking and returning typed objects, so each can be tested alone. `run_extraction(document_id, trigger)` in `services/extraction/runner.py` chains them under the advisory lock (ADR-0005). The CLI and the runner both call it.

### 2. Data model

```mermaid
erDiagram
  entities ||--o{ documents : reports
  periods ||--o{ facts : "for"
  documents ||--o{ document_pages : has
  documents ||--o{ extraction_runs : "extracted by"
  extraction_runs ||--o{ facts : produced
  extraction_runs ||--o{ findings : raised
  documents ||--o{ facts : "source of"
  documents ||--o{ findings : about

  entities { text id PK; text legal_name; text registered_number }
  periods { text id PK; date start_date; date end_date }
  documents { uuid id PK; text catalog_id UK; text sha256 UK; text media_type; int pages; bool text_layer; text doc_type; text entity_id FK; text basis; text period_id FK; text unit; bool audited; text status; text financial_data; text storage_key; timestamptz created_at }
  document_pages { uuid document_id FK; int page_no; text text; text text_source; uuid ocr_run_id FK; text ocr_model; text ocr_prompt_version }
  extraction_runs { uuid id PK; uuid document_id FK; text status; text trigger; text owner; timestamptz started_at; timestamptz finished_at; timestamptz heartbeat_at; text input_sha256; jsonb prompt_versions; text schema_version; jsonb models_used; int input_tokens; int output_tokens; numeric cost_usd; text error }
  facts { uuid id PK; uuid document_id FK; uuid run_id FK; text line_item; text label_as_printed; text period_as_printed; text period_id FK; text entity_id FK; text basis; numeric value; text unit; text value_as_printed; text scale_as_printed; int page_no; text snippet; numeric confidence; text model_id; bool is_preferred }
  findings { uuid id PK; uuid run_id FK; uuid document_id FK; text check_code; text severity; text status; text period_id; text message; jsonb details }
```

- `facts.value` is `NUMERIC(20,4)`; `unit` is `EUR`, `count` or `percent`. No floats anywhere (CLAUDE.md §3).
- `findings.status` is `passed` or `failed`. `severity` is `error`, `warning` or `info`. `details` holds fact IDs and expected and actual values as strings.
- Constraints:
  - a unique partial index on `facts (line_item, period_id, entity_id, basis) WHERE is_preferred`, plus a check that `is_preferred` is false when `line_item = 'other'`;
  - `document_pages` has primary key `(document_id, page_no)`;
  - `extraction_runs.status` is checked against its five values.
- One Alembic revision, `0002_extraction_model`, with a working `downgrade()`. `entities` and `periods` are seeded from the catalogue by `ingest`, not by the migration.

### 3. Canonical line items (draft, reviewed with the spec)

| Statement | Codes |
| --- | --- |
| Income | `revenue`, `cost_of_sales`, `gross_profit`, `administrative_expenses`, `other_operating_income`, `operating_profit`, `finance_income`, `finance_costs`, `profit_before_tax`, `tax`, `profit_for_period`, `depreciation_amortisation`, `ebitda_as_reported` |
| Balance | `intangible_assets`, `property_plant_equipment`, `non_current_assets`, `trade_receivables`, `other_receivables`, `cash`, `current_assets`, `total_assets`, `trade_payables`, `current_liabilities`, `borrowings_current`, `borrowings_non_current`, `non_current_liabilities`, `total_liabilities`, `net_current_assets`, `net_assets`, `share_capital`, `retained_earnings`, `total_equity` |
| Cash flow | `cash_from_operations`, `capex`, `cash_from_investing`, `cash_from_financing`, `net_change_in_cash`, `opening_cash`, `closing_cash` |
| KPI | `customer_accounts`, `employees` |

`ebitda_as_reported` is stored only when a document prints it. 005 computes EBITDA itself and compares the two.

### 4. LLM calls

| Call | Model (settings) | Input | Output schema |
| --- | --- | --- | --- |
| OCR page | `LLM_EXTRACTION_MODEL`; `LLM_REASONING_MODEL` if the eval shows Sonnet falls short on scans | one rendered page image (`pypdfium2`, 200 dpi PNG) | `PageTranscript { text, tables_markdown, legibility }` |
| Classify (uploads only) | extraction | the first 3 pages' text | `Classification { doc_type, period, entity_name_as_printed, basis, unit, confidence }` |
| Extract | extraction | the statement pages' text with page markers, plus the line-item list | `ExtractedFigures { figures: [Figure] }` (AC-5 fields) |

- Prompts live in `app/llm/prompts/{ocr,classify,extract}.py` as versioned constants (`EXTRACT_PROMPT_VERSION = "1"`). The system prompt and line-item list come first, so prompt caching applies.
- `AnthropicLLMClient` implements `LLMClient.complete(prompt, *, schema)` with `messages.parse(output_format=schema)`. It sets `max_retries=3`, a timeout from settings, and an explicit effort setting. It checks `stop_reason`, records `response.model`, and doesn't send `fallbacks` (ADR-0010).
- **Statement page selection** (rules in code, tested, no LLM call):
  - A statement **starts** on a page whose text matches a statement heading ("statement of financial position", "balance sheet", "cash flow", "profit and loss", "income statement", "statement of comprehensive income").
  - It **continues** onto each following page until one of these happens: the next page starts another statement heading; the next page has no numeric table lines (fewer than 3 lines ending in a number); or 4 pages have been taken. This catches statements that run over without repeating their heading.
  - Press releases send their highlight and financial-table pages.
  - If no heading matches in a document with `financial_data ≠ none`, all its pages are sent, and an `info` finding records that selection fell back.
- New settings: `ANTHROPIC_API_KEY`, `LLM_EXTRACTION_MODEL`, `LLM_REASONING_MODEL`, `LLM_TIMEOUT_SECONDS`, `LLM_EXTRACTION_EFFORT`, `DOCUMENT_STORE` (`local` or `s3`), `DOCUMENT_STORE_PATH`, `S3_BUCKET`. `.env.example` is updated.

### 5. Errors

| Case | Result |
| --- | --- |
| Hash mismatch on ingest | CLI exits 1, naming the file; nothing is registered |
| Unsupported format | Document rejected, with an `unsupported_format` finding when uploaded (005) |
| Schema validation failure or refusal | That step fails; the run is `failed` with the error stored; earlier stages' outputs aren't loaded |
| Unparseable value, or provenance not verified | That figure becomes a finding; the run still succeeds |
| Accounting check fails | A finding with the fact IDs; the facts are still loaded, since the check informs and doesn't censor |
| Another run active | API: waits `queued`. CLI: exits 3, naming the active run |
| Lock lost mid-run | The runner stops and marks the run `failed`; `load` is fenced (ADR-0005) |

### 6. Test plan

- **Unit** (no Docker, no network): format sniffing; value parsing (the AC-6 table); the provenance check; each accounting check; precedence; schema shape (no numeric fields); page selection; `AnthropicLLMClient` against a stubbed HTTP transport (stop reasons, logging, no `fallbacks`).
- **Integration** (testcontainers Postgres, `integration` marker), using the fake `LLMClient` with recorded outputs: ingest (mismatch, duplicate, idempotency); a full run on a fixture PDF; re-run replacement; the fenced load; two-connection lock tests (AC-11); recovery.
- **Eval** (real API, founder-run, never in CI): `app.cli eval` on the real corpus (AC-14). The numbers go in the PR and `docs/validation.md`.
- **Fixture documents:** small generated PDFs (one text-layer statement, one image-only page). The real corpus is never in the repo (CLAUDE.md §6).

## Tasks

Groups are Linear issues (`[S3] 004 G<k>`). Order: G1 → G2 → G3 → G4 → G5. G2's OCR and G3 can overlap once G1 has merged.

### G1: Data model and ingest (AC-1, AC-2): target Mon 7 Dec

- [ ] T1 Migration `0002_extraction_model`, ORM models and the ERD in this spec. *Test:* the migration upgrades and downgrades (integration).
- [ ] T2 `DocumentStore` (local and S3), the catalogue loader (Pydantic over `data-catalog.yaml`), and the `ingest` stage and CLI command. *Test:* AC-1 and AC-2 tests.
- [ ] T3 Settings, `.env.example` and the `anthropic` dependency. *Test:* settings load.

### G2: Parse and OCR (AC-3, AC-12): target Tue 8 Dec

- [ ] T4 Text-layer page parsing (`pypdf`). *Test:* fixture PDF pages.
- [ ] T5 `AnthropicLLMClient` (ADR-0010) and the OCR stage with `pypdfium2` rendering. *Test:* the client unit tests (AC-12); OCR with the fake client.
- [ ] T6 **Founder:** OCR smoke on the FY2025 statements' first 3 pages, with the transcript reviewed by eye. *Evidence:* a screenshot or excerpt (no full text in Linear).

### G3: Classify, extract, normalise (AC-4 to AC-7): target Wed 9 Dec

- [ ] T7 Line-item list, the reviewed label table (seeded from the text-layer statements' row labels), period-phrase table, page selection (including continuation pages), prompts and schemas. *Test:* schema shape; page-selection unit tests (a statement continuing without a heading, the fallback); period-mapping table tests.
- [ ] T8 `normalise.py` (value parsing) and the provenance check. *Test:* AC-6 and AC-7 tables.
- [ ] T9 Classify (catalogue path, plus the LLM path for uploads) and the extract stage. *Test:* integration with recorded fake outputs.

### G4: Validate, precedence, load, runner (AC-8 to AC-11): target Thu 10 Dec

- [ ] T10 Accounting checks and cross-document checks. *Test:* per-check unit tests.
- [ ] T11 Precedence (`is_preferred`). *Test:* per-rule unit tests.
- [ ] T12 Fenced `load`, the runner, the advisory lock and recovery, and the CLI `extract` command. *Test:* AC-10 and AC-11 integration tests.
- [ ] T13 The `report` CLI command (AC-13's interim inspection). *Test:* CLI output on the integration fixture.

### G5: Eval and the full corpus run (AC-14, AC-15): target Fri 11 Dec

- [ ] T14 The `eval` CLI. **The founder confirms each golden value**; the agent drafts candidates from text-layer documents, and the founder reads the scans. *Test:* eval scoring unit tests.
- [ ] T15 Dry-run cost estimate, then **founder-confirmed** full run. Record `docs/validation.md` (accuracy, findings summary, cost) and `docs/assumptions.md` entries. *Evidence:* AC-14, AC-15.

**Estimated full-run cost** (to be replaced by `--dry-run`'s count): OCR of about 68 scan pages plus extraction from about 10 documents comes to **under $10 on Sonnet 5.5**. Re-runs while tuning prompts cost the same each time.

## Verification

_Filled in as ACs are met: AC → evidence._
