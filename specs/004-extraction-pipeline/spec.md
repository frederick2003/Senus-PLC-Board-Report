# 004: Extraction pipeline

| | |
| --- | --- |
| **Status** | Approved, 3 Dec 2026. **Amended 9 Dec 2026** (trimmed for the new brief, SEN-58) |
| **Sprint** | Approve in 2; build in 3 (corpus extracted by **Sat 12 Dec**) |
| **Depends on** | 001 (shipped); C-1 `data-catalog.yaml` (done); ADR-0005, ADR-0010 (accepted); an Anthropic API key (SEN-28) |
| **Unblocks** | 005 (this pipeline becomes stage 1 of the agentic plan, ADR-0012); 006 (the historicals builder reads these facts) |
| **Linear** | [004 Extraction pipeline](https://linear.app/myzentry/project/004-extraction-pipeline-4f07c94e3be4) |

## Amendment, 9 Dec 2026 (SEN-58)

The brief changed to an agentic 5-year financial plan (CLAUDE.md §1). Extraction is now **stage 1 (Ingestion)** of that plan, not the whole product. The founder chose to trim this spec to its essentials, to free about 4 days for the planning stages. **Where this section and the text below disagree, this section wins.**

- **Dropped:**
  - **AC-7, check 6 (the column check).** `facts.column_checked` stays in the schema (migration `0002`) but is always `false`, and the `report` list of unchecked columns is dropped.
  - **The 70-code reviewed label table (AC-7, check 4).** In its place:
    - a **small canonical line-item list**: only what the historicals builder (spec 006) and the drivers need, about 35 codes;
    - a **seed label table** of the labels seen in the five primary-statement documents.

    The list must include the inputs that spec 006 needs for its drivers and KPIs, beyond the statement lines: `staff_costs`, `employees_average` (count), `trade_creditors` and `trade_debtors`, where printed.

    The model proposes the `line_item`. Code accepts it when the label is in the seed table and maps there. When the label isn't in the table, code accepts it only if the proposed code is on the list, and records an `info` finding `label_unseen` for review. A label that the table maps to a **different** line item still fails (`label_unmapped`).
- **Simplified:**
  - **AC-11:** one run at a time through the advisory lock, plus recovery of `running` rows on start-up. The queue state for API runs isn't needed, because stages run one at a time under the ADR-0012 orchestrator.
  - **AC-14:** the eval covers **about 20 key figures**, not 15 or more per document. Each of the five primary-statement documents contributes turnover, gross profit, the operating result, cash and net assets, where printed. The unchecked-column rate is dropped.
- **No longer cut:** AC-4's LLM classification of uncatalogued uploads. The brief requires uploading an organisation's documents, so it is needed now.
- **Kept unchanged** (never cut):
  - AC-5 and AC-6: the model returns printed strings, and code parses value, scale and sign;
  - AC-7, checks 1–3 and 5: snippet on the page, value as a complete token, label in the snippet, period mapping;
  - AC-8: accounting checks;
  - AC-9: cross-document checks and precedence;
  - AC-10: one fenced load and the run log;
  - AC-12: LLM call logging.
- **Wrapped as agent tools (spec 005):** the stages below become the Ingestion agent's tools (`list_documents`, `read_page`, `ocr_page`, `record_figure`, `record_narrative`). `record_figure` runs AC-6 and AC-7 and returns either the fact or the finding to the agent. **Narrative** (strategy, customers, pricing, headcount, risks) is recorded as page-cited excerpts for the drivers agent. That replaces the embeddings that spec 006 used to plan.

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
- **Units:** tables in whole euro. Press-release highlights are **truncated**, not rounded, to €k or €m (836,991 is printed "€836k").
- **Signs are printed three ways:** brackets in the statutory accounts and the FY2026 preliminary results; a minus in the H1 cash flow and balance sheet; and **unsigned, with the sign carried by the label**, in the H1 profit and loss ("Group operating loss 483,753").
- **Precedence rules 1–4:** duplicates are ingested once; versions are judged by content; audited and final beats preliminary; a disagreement is a finding, never silently resolved.

**What reading the documents showed (3 Dec 2026).** This shapes the design below. Rendered scan pages and the text-layer statements were read by eye; the details are in `data-catalog.yaml`.

- **The scans are clean.** At about 150 dpi the FY2026 and FY2025 statements are fully legible, so vision OCR is low-risk. Both are audited (unmodified opinions) and `mixed` basis, with consolidated and company statements on known pages.
- **The format is Irish FRS 102, not IFRS.** The labels are "Turnover", "Debtors", "Creditors: amounts falling due within one year", "Total Assets less Current Liabilities", "Net Assets", "Capital and Reserves". There is no printed "total assets" or "total liabilities". The line items and checks below follow this format.
- **Five periods, not three.** The FY2025 accounts and the Information Document carry **FY2024** comparatives; the H1 release carries **H1 FY2025**. The catalogue now lists both.
- **The accounts reconcile when checked by hand.** FY2026: turnover 998,002 − cost of sales 178,355 = gross profit 819,647. The cash-flow adjustments sum to the printed (696,806). Closing cash of 135,222 equals the balance sheet. The FY2026 preliminary results match the audited report line for line.
- **One real discrepancy to surface.** The H1 release's highlights give HY25 gross profit as "€272.0k", but its own table prints 272,331.
- **Some subtotals have no label** (e.g. current assets of 604,635). The text layer of the preliminary results' company balance sheet (p10) is damaged.
- **The KPIs exist for one year only.** FY2025: 138 customer accounts (36 Enterprise, 98 Independent, 4 R&D) and revenue by channel 69% / 4% / 27% (Information Document). FY2026: "14 Senus ERA clients" (highlights). H1 FY2026: bank debt €76.5k and an "approx. €700k" closed pipeline.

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
- **AC-5:** Extraction returns, for each figure, the following fields, validated against the Pydantic schema: `line_item` (from the canonical list, or `other`), `period`, `entity` and `basis` (as printed), `label_as_printed` (the row label exactly as printed), `period_as_printed` (the column or heading text that names the period, e.g. `30 June 2025` or `6 months to 31 Dec 2025`), `value_as_printed` (the exact characters), `unit_as_printed` (the unit text the value is read under, exactly as printed: a table's column heading such as `€` or `€'000`, or the value's own suffix such as `€836k`), `page`, `snippet` (verbatim) and `confidence`. **The model never returns a computed or converted number.** *Verify:* the schema in `app/llm/schemas/`; a prompt review checklist in the PR; a test that the schema has no numeric value field.
- **AC-6:** **Code**, not the model, turns `value_as_printed` and `unit_as_printed` into an exact `Decimal` value **in its line item's unit** (Design §3: `EUR`, `count` or `percent`), in the canonical sign of that line item:
  - **scale is established by code from printed evidence, never taken from the model.** `unit_as_printed` must occur on the page, either in the value's own column heading or as the value's own suffix (`k`, `m`). Code maps it to a scale through a fixed table (`€` → units, `€'000` or `€k` → thousands, `€m` → millions). If the unit text isn't on the page, or doesn't map, the candidate becomes a `scale_unverified` finding and no fact. So a `€'000` table can't be loaded as euros;
  - **units:** only `EUR` values take the euro scale. A `count` must be a whole number (138). A `percent` is stored as printed (`69%` → 69). A value whose printed form doesn't fit its unit (e.g. `€138` for a count) becomes a `value_unparseable` finding;
  - brackets and a leading minus mean negative; thousands separators are removed; `-`, `—`, `nil` and `0` mean zero; scale multiplies as a `Decimal`;
  - an **unsigned** value takes its sign from the **label's sign rule** in the reviewed label table: `cost` (a cost or expense printed unsigned is stored negative), `loss` (a "loss" printed unsigned is stored negative), or `as_printed`. This covers H1's "Cost of sales 64,861" and "Group operating loss 483,753";
  - a string it can't parse becomes a `value_unparseable` finding, and no fact.

  The accounting checks (AC-8) catch any sign rule that is wrong. *Verify:* table-driven unit tests covering `(1,234)`, `-124,837`, `1.2m`, `€836,991`, `€836k`, `-`, `nil`, `€0.8m`, plus H1's unsigned cost and loss rows.
- **AC-7:** **The provenance check.** A figure is loaded as a fact only if **all** of these hold (text compared whitespace- and case-normalised):
  1. its `snippet` occurs on its `page`;
  2. `value_as_printed` equals a **complete numeric token** in the snippet, including its brackets or sign, so `(100)` can never be loaded as `100`;
  3. `label_as_printed` occurs within the snippet, so the number is tied to its row;
  4. **The line item is decided in code, not by the model.** `label_as_printed` (normalised) must appear in the reviewed **label table** (`app/domain/line_item_labels.yaml`: printed labels → `line_item`), and map to the `line_item` the model proposed. An unknown label, or one mapped elsewhere (`assets` proposed as `revenue`), fails. The founder extends the table by reviewing `label_unmapped` findings; each addition is a reviewed commit;
  5. `period_as_printed` occurs on the page **and** maps to the figure's `period` through a deterministic table in code (period-end dates and phrases such as `2025`, `30 June 2025`, `31-Dec-25`, `Six months to 31-Dec-24` → `FY2024`, `H1 FY2025`, `FY2025`, `H1 FY2026`, `FY2026`). Balance-sheet values take the period whose end date is their "as at" date;
  6. **Column check, wherever the row's structure survives.** In the documents read, a text-layer row reads `label value-1 value-2` in the header's column order, and an OCR transcript keeps tables as Markdown columns. So code checks that the value's position among the row's numbers matches the position of its period heading in the header. A mismatch is a `provenance_unverified` finding.

  **Remaining limit (stated, not hidden):** where a page's row structure is lost (as on the preliminary results' damaged company balance sheet, p10), check 6 can't run, and the fact is loaded with `column_checked = false`. The accounting checks (AC-8) and the next year's printed comparatives (AC-9) are only **partial safeguards** there: a whole statement read from the wrong column can still balance, and the comparatives may not be published yet. So the `report` command lists every fact with `column_checked = false` for **manual verification**, and the result goes in `docs/validation.md`. The eval (AC-14) measures the rate, and `docs/assumptions.md` records the limit. A figure that fails any check becomes a finding (`provenance_unverified`, or `label_unmapped` for check 4), keeping the candidate and the failed check in its details, and no fact is created. *Verify:* unit tests per check: a match; wrong page; invented snippet; value only a substring (`(100)` vs `100`); label not in snippet; `assets` proposed as `revenue`; unknown label; period text missing; period text mapping to a different period.

**Validate**

- **AC-8:** The accounting checks run on every document and period loaded, and store a finding (with the fact IDs used) when a check fails beyond a tolerance. The tolerance is the **sum of each operand's printing uncertainty**: half a unit for a whole-euro table value (€0.50), and **one full unit for a value printed to €k or €m**, because the highlights truncate rather than round (€1,000 for "€836k", €100 for "€289.9k"). A statement whose printed parts don't add up, but whose true values do, is therefore never flagged. The checks, in the FRS 102 layout (labelled lines only, since unlabelled subtotals aren't loaded):
  - fixed assets + **current assets, each counted once** (debtors, cash, and stocks where printed) + creditors due within one year (negative) = total assets less current liabilities. If the statement has a current-asset line whose label is unmapped, the check is recorded as `not_run` with the reason, never as a failure;
  - total assets less current liabilities + creditors due after one year + provisions (both negative) = net assets;
  - net assets = equity attributable to owners (share capital + share premium + retained earnings);
  - statement subtotals (gross profit, operating profit, profit before tax, net current assets, net assets);
  - opening cash + net movement = closing cash;
  - cash-flow closing cash = balance-sheet cash.

  Checks that pass are recorded as `passed` too, so the UI can show what was checked. *Verify:* unit tests per check with golden fixtures, plus the findings list for the real corpus in `docs/validation.md`.
- **AC-9:** **Cross-document checks and precedence.** Distinct facts with the same `(line_item, period, entity, basis)`, **whether from different documents or the same one** (e.g. a press release's highlights against its own tables), are compared within the sum of both facts' rounding uncertainty (as in AC-8). **`other` never becomes a fact.** A candidate whose label is unknown or proposed as `other` is kept, with its full details, inside its `label_unmapped` finding (AC-7). That's what the founder reviews to extend the label table, and what the eval reports as unmapped. Labels known to be irrelevant are mapped to `ignore` in the label table and dropped without a finding. A disagreement is a `cross_document_conflict` finding naming both facts (rule 4). Exactly one fact per key is marked `is_preferred`, by rules 2 and 3: final over superseded; audited over unaudited; primary statements over summary figures; then the most precise unit. *Verify:* unit tests per rule. On the corpus: the H1 release is checked against itself, the FY2026 preliminary results against the FY2026 annual report (expect no conflicts), and FY2025 and FY2024 against the Information Document and the comparatives. **Expected finding:** H1 highlights' HY25 gross profit "€272.0k" against the table's 272,331. If the run doesn't raise it, AC-9 isn't met.

**Load and runs**

- **AC-10:** Each run is an `extraction_runs` row with status, trigger, owner, timings, input SHA-256, prompt and schema versions, the serving model of every call, and token and cost totals. `load` writes facts, findings and `succeeded` in **one transaction**, fenced on the run's status and owner (ADR-0005). It replaces that document's earlier facts and findings, so a re-run never duplicates them. *Verify:* integration tests: a re-run with no duplicates; a run whose row was set to `interrupted` writes nothing.
- **AC-11:** **One run at a time across the API and CLI** (a Postgres advisory lock). A second CLI run is refused with a message naming the active run. A second API run waits as `queued`. Recovery under the lock marks other `running` rows `interrupted`. The API's start-up recovery also marks `queued` rows left by a previous process. *Verify:* integration tests with two connections.
- **AC-12:** Every LLM call logs `model` (the serving model), `input_tokens`, `output_tokens`, `cache_read_input_tokens` and `duration_ms`, and never logs prompt or document text. A `refusal` or `max_tokens` stop fails that step as a stored error. *Verify:* unit tests on `AnthropicLLMClient` with a stubbed SDK transport; a log assertion that no page text appears.
- **AC-13:** *(Moved to spec 005; still true after the 9 Dec amendment.)* The read endpoints for documents, runs, facts and findings ship in 005, behind `CurrentUser` (ADR-0004, backend/CLAUDE.md). That way nothing is exposed before auth exists. In 004, the founder inspects results with `python -m app.cli report --run <id>`, which prints the run, fact counts by document and the findings. *Verify:* CLI output in the PR.

**Quality**

- **AC-14:** **An eval set** in `AI/evals/extraction/golden.yaml` holds hand-checked figures for the five primary-statement documents, **all printed line items from Design §3** (nothing derived), taken from the statements each document actually contains:
  - **full sets of statements** (FY2026 annual report, FY2025 accounts, FY2026 preliminary results, H1 FY2026 release): at least 15 each, covering profit and loss (turnover, gross profit, operating result, profit or loss), balance sheet (cash, debtors, total assets less current liabilities, net assets, equity) and cash flow (net cash from operating, investing and financing activities; closing cash);
  - **the re-registration balance sheet** (company only, no profit and loss or cash flow): all 13 labelled lines it prints (p6, read on 3 Dec), from tangible assets to equity.

  Derived totals, such as total assets, are evaluated with the metrics in spec 005, not here. `python -m app.cli eval` reports, per document and overall:
  - recall: golden figures found;
  - exact-value accuracy: of those found, how many have the right value;
  - provenance pass rate;
  - unchecked-column rate: the share of loaded facts with `column_checked = false` (AC-7, check 6), each of which needs manual verification.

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
- **Canonical line items:** a fixed list (about 70 codes in the FRS 102 layout, built from the labels the documents actually print) in `app/domain/line_items.py`, with a reviewed label table that decides the line item and its sign. The model must choose from it or return `other`, so metrics in 005 can rely on stable codes. The list is reviewed with this spec (Design §3).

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
  document_pages ||--o{ facts : "cited by"
  documents ||--o{ findings : about
  periods ||--o{ findings : "checked for"

  entities { text id PK; text legal_name; text registered_number }
  periods { text id PK; date start_date; date end_date }
  documents { uuid id PK; text catalog_id UK; text sha256 UK; text media_type; int pages; bool text_layer; text doc_type; text entity_id FK; text basis; text period_id FK; text unit; bool audited; text status; text financial_data; text storage_key; timestamptz created_at }
  document_pages { uuid document_id FK; int page_no; text text; text text_source; uuid ocr_run_id FK; text ocr_model; text ocr_prompt_version }
  extraction_runs { uuid id PK; uuid document_id FK; text status; text trigger; text owner; timestamptz started_at; timestamptz finished_at; timestamptz heartbeat_at; text input_sha256; jsonb prompt_versions; text schema_version; jsonb models_used; int input_tokens; int output_tokens; numeric cost_usd; text error }
  facts { uuid id PK; uuid document_id FK; uuid run_id FK; text line_item; text label_as_printed; text period_as_printed; text period_id FK; text entity_id FK; text basis; numeric value; text unit; text value_as_printed; text unit_as_printed; int page_no; bool column_checked; text snippet; numeric confidence; text model_id; bool is_preferred }
  findings { uuid id PK; uuid run_id FK; uuid document_id FK; text check_code; text severity; text status; text period_id FK; text message; jsonb details }
```

- `facts.value` is `NUMERIC(20,4)`; `unit` is `EUR`, `count` or `percent`. No floats anywhere (CLAUDE.md §3).
- `findings.status` is `passed`, `failed` or `not_run`. `severity` is `error`, `warning` or `info`. `details` holds fact IDs and expected and actual values as strings.
- Constraints:
  - a unique partial index on `facts (line_item, period_id, entity_id, basis) WHERE is_preferred`, and a check that `line_item` is never `other`;
  - `document_pages` has primary key `(document_id, page_no)`;
  - `extraction_runs.status` is checked against its five values (`queued`, `running`, `succeeded`, `failed`, `interrupted`, ADR-0005), and `trigger` against `cli` and `upload`;
  - the other closed sets are checked too: `documents.basis`, `status` and `financial_data` (the catalogue's values), and `document_pages.text_source` (`text_layer`, `vision_ocr`);
  - `findings.period_id` is a foreign key to `periods` (added in T1, so a finding can't name an unknown period);
  - `facts.basis` is `consolidated` or `company`, never `mixed`: a mixed document's statements each carry their own basis, and the preferred-fact index keys on it;
  - **provenance is enforced by the database** (CLAUDE.md §2.1): `facts (document_id, page_no)` references `document_pages`, so a fact cites a page that exists in its own document; `extraction_runs` has a unique `(id, document_id)`, and both `facts (run_id, document_id)` and `findings (run_id, document_id)` reference it, so a fact or finding can't pair one document with another document's run. `document_pages (ocr_run_id, document_id)` references it too, so an OCR'd page's run is a run of its own document; and a check requires `ocr_run_id`, `ocr_model` and `ocr_prompt_version` all set for a `vision_ocr` page and all null for a `text_layer` page (AC-3; added after CodeRabbit's review of PR #48). Every finding therefore has a run; a finding with no run (e.g. an `unsupported_format` upload in 005) needs a schema change then.
- **Deletion policy:** documents are never deleted; ingest is idempotent and a re-run replaces a document's facts and findings (AC-10), not the document. So foreign keys have no cascades, except `document_pages`, which is deleted with its document.
- Nullability follows the catalogue: `documents.catalog_id` is null for an uncatalogued upload (005); `basis`, `period_id`, `unit` and `audited` are null where the catalogue has no value; `entities.registered_number` is null for the UK subsidiaries. Constraint names follow the naming convention in `app/models/base.py`.
- One Alembic revision, `0002_extraction_model`, with a working `downgrade()`. `entities` and `periods` are seeded from the catalogue by `ingest`, not by the migration.

### 3. Canonical line items and labels

Built from the labels printed in the five primary-statement documents (FRS 102 layout). **Canonical sign:** income and inflows are positive; costs, losses, liabilities and outflows are negative, as the statutory accounts print them.

| Statement | Code (example printed labels) |
| --- | --- |
| Profit and loss | `turnover` (Turnover), `cost_of_sales`, `gross_profit`, `distribution_costs`, `administrative_expenses`, `other_operating_income`, `operating_profit` (Group operating loss; Operating Profit / (Loss)), `exceptional_items`, `other_gains_losses`, `profit_before_interest` (Loss before interest), `interest_payable` (Interest payable and similar expenses), `profit_before_tax` (Loss before taxation), `tax` (Tax on loss; Tax expense), `profit_for_period` (Loss for the financial year; Loss for the period; Profit / (Loss) After Tax), `fx_on_net_investment`, `total_comprehensive_income` |
| Balance sheet | `stocks`, `intangible_assets`, `goodwill`, `development_costs`, `tangible_assets`, `investments` (company), `fixed_assets`, `debtors`, `trade_debtors`, `cash` (Cash and cash equivalents), `creditors_within_one_year` (Creditors: amounts falling due within one year), `contingent_consideration`, `net_current_assets`, `total_assets_less_current_liabilities`, `creditors_after_one_year`, `provisions`, `net_assets` (Net Assets/(Liabilities)), `share_capital`, `share_premium`, `retained_earnings`, `equity` (Equity attributable to owners of the company) |
| Cash flow | `depreciation`, `amortisation`, `cash_generated_from_operations`, `interest_paid`, `tax_paid`, `net_cash_operating`, `payments_intangible_assets`, `payments_tangible_assets`, `net_cash_investing`, `issue_of_shares`, `new_loans` (New long term loan), `loan_repayments` (**gross** repayments only: Repayment of short term loan), `net_loan_movement` (Receipt / (Repayment) of loans: borrowing and repayment netted, so never treated as repayments), `net_cash_financing`, `net_change_in_cash`, `opening_cash`, `closing_cash` |
| KPI (unit `count` unless noted) | `customer_accounts`, `customers_enterprise`, `customers_independent`, `customers_rd`, `revenue_share_enterprise` (`percent`), `revenue_share_independent` (`percent`), `revenue_share_rd` (`percent`), `bank_debt` (`EUR`), `era_clients` |

Every line item declares its **parent**, where it's a component of a printed subtotal: `trade_debtors` → `debtors`; `goodwill` and `development_costs` → `intangible_assets`; `intangible_assets` and `tangible_assets` → `fixed_assets`. **A sum counts each amount once:** it uses a subtotal when it's printed, otherwise all of its children. If neither the subtotal nor a complete set of children can be established from the printed lines, the check is `not_run`, with the reason.

Every line item declares its unit in `app/domain/line_items.py`: `EUR` for all statement lines, and as shown for KPIs. AC-6 converts by that unit.

- **The label table** (`app/domain/line_item_labels.yaml`) maps each normalised printed label to a `line_item` and a **sign rule** (`as_printed`, `cost` or `loss`, per AC-6). It is seeded from the labels above and grows only through reviewed commits (AC-7, check 4).
- **Ambiguous labels are mapped by context.** "Fixed Assets" is both a section heading and a subtotal; it maps only when the row has values. "Exceptional items" appears twice in the FY2026 cash flow, with opposite signs (add-back and payment); the label table maps it in the cash flow to `ignore`, since the two lines net to zero and carry no metric.
- **What metrics can rely on (for spec 005):**
  - three financial years (FY2024–FY2026) and two half-years (H1 FY2025, H1 FY2026) of turnover, gross profit, operating result and cash;
  - debt service: `interest_paid` plus **gross** `loan_repayments`, which are printed for FY2025 and FY2026, so DSCR is computable for those years. EBITDA is negative, so 005 shows it as "not meaningful", with the reason. H1 FY2026 prints only a net loan movement, so its debt service is "not disclosed", never inferred;
  - customer and channel KPIs for FY2025 only;
  - nothing monthly, so MoM is "not disclosed";
  - no bookings (the H1 "pipeline" figure is not bookings).

### 4. LLM calls

| Call | Model (settings) | Input | Output schema |
| --- | --- | --- | --- |
| OCR page | `LLM_EXTRACTION_MODEL`; `LLM_REASONING_MODEL` if the eval shows Sonnet falls short on scans | one rendered page image (`pypdfium2`, 200 dpi PNG) | `PageTranscript { text, tables_markdown, legibility }` |
| Classify (uploads only) | extraction | the first 3 pages' text | `Classification { doc_type, period, entity_name_as_printed, basis, unit, confidence }` |
| Extract | extraction | the statement pages' text with page markers, plus the line-item list | `ExtractedFigures { figures: [Figure] }` (AC-5 fields) |

- Prompts live in `app/llm/prompts/{ocr,classify,extract}.py` as versioned constants (`EXTRACT_PROMPT_VERSION = "1"`). The system prompt and line-item list come first, so prompt caching applies.
- `AnthropicLLMClient` implements `LLMClient.complete(prompt, *, schema)` with `messages.parse(output_format=schema)`. It sets `max_retries=3`, a timeout from settings, and an explicit effort setting. It checks `stop_reason`, records `response.model`, and doesn't send `fallbacks` (ADR-0010).
- **Statement page selection** (rules in code, tested, no LLM call):
  - When the catalogue lists a document's `statements` with page numbers (the two audited scans, after the 3 Dec reading pass), those pages are used, with each statement's basis. The rules below apply only to documents without a list.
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

- [x] T1 Migration `0002_extraction_model`, ORM models and the ERD in this spec. *Test:* the migration upgrades and downgrades (integration). *Evidence:* `tests/migrations/test_migrations.py` (`test_extraction_model_upgrade_creates_tables_and_constraints`, `test_extraction_model_downgrade_to_0001_removes_tables`, `test_orm_models_match_migrated_schema`) and `tests/models/test_extraction_constraints.py`, green in `ci/scripts/backend-check.sh` (SEN-52).
- [ ] T2 `DocumentStore` (local and S3), the catalogue loader (Pydantic over `data-catalog.yaml`), and the `ingest` stage and CLI command. *Test:* AC-1 and AC-2 tests.
- [x] T3 Settings, `.env.example` and the `anthropic` dependency. *Test:* settings load. *Evidence:* `tests/core/test_config.py` (defaults, environment, key never in `repr`, `s3` without a bucket rejected), green in `ci/scripts/backend-check.sh` (SEN-52).

### G2: Parse and OCR (AC-3, AC-12): target Tue 8 Dec

- [ ] T4 Text-layer page parsing (`pypdf`). *Test:* fixture PDF pages.
- [ ] T5 `AnthropicLLMClient` (ADR-0010) and the OCR stage with `pypdfium2` rendering. *Test:* the client unit tests (AC-12); OCR with the fake client.
- [ ] T6 **Founder:** OCR smoke on the FY2025 statements' first 3 pages, with the transcript reviewed by eye. *Evidence:* a screenshot or excerpt (no full text in Linear).

### G3: Classify, extract, normalise (AC-4 to AC-7): target Wed 9 Dec

- [ ] T7 The canonical line-item list (about 35 codes; amended 9 Dec), the seed label table, the period-phrase table, page selection (including continuation pages), prompts and schemas. *Test:* schema shape; page-selection unit tests (a statement continuing without a heading, the fallback); period-mapping table tests.
- [ ] T8 `normalise.py` (value parsing) and the provenance check. *Test:* AC-6 and AC-7 tables.
- [ ] T9 Classify (catalogue path, plus the LLM path for uploads) and the extract stage. *Test:* integration with recorded fake outputs.

### G4: Validate, precedence, load, runner (AC-8 to AC-11): target Thu 10 Dec

- [ ] T10 Accounting checks and cross-document checks. *Test:* per-check unit tests.
- [ ] T11 Precedence (`is_preferred`). *Test:* per-rule unit tests.
- [ ] T12 Fenced `load`, the runner, the advisory lock and recovery, and the CLI `extract` command. *Test:* AC-10 and AC-11 integration tests.
- [ ] T13 The `report` CLI command (AC-13's interim inspection; no column list since 9 Dec). *Test:* CLI output on the integration fixture.

### G5: Eval and the full corpus run (AC-14, AC-15): target Fri 11 Dec

- [ ] T14 The `eval` CLI over about 20 key figures (amended 9 Dec). **The founder confirms each golden value**; the agent drafts candidates from text-layer documents, and the founder reads the scans. *Test:* eval scoring unit tests.
- [ ] T15 Dry-run cost estimate, then **founder-confirmed** full run. Record `docs/validation.md` (accuracy, findings summary, cost) and `docs/assumptions.md` entries. *Evidence:* AC-14, AC-15.

**Estimated full-run cost** (to be replaced by `--dry-run`'s count): OCR of about 68 scan pages plus extraction from about 10 documents comes to **under $10 on Sonnet 5.5**. Re-runs while tuning prompts cost the same each time.

## Verification

_Filled in as ACs are met: AC → evidence._
