# 006: Financial model (historicals, forecast, scenarios, exports)

| | |
| --- | --- |
| **Status** | Draft, 9 Dec 2026 |
| **Sprint** | Approve Thu 10 Dec. Build: G1 Sun 13 Dec (Sprint 3); G2–G5 Tue 15 to Thu 17 Dec (Sprint 4) |
| **Depends on** | 004, amended 9 Dec (preferred facts with provenance); ADR-0012 (agents reach the engines only through tools) |
| **Unblocks** | 005 stages 3–6, the scenario switcher, and the Excel and PPTX exports |
| **Linear** | 006 Financial model (Project to create on approval) |

## Requirements

### Context

The brief (CLAUDE.md §1) asks for four things:

- a **3-year historical** P&L, balance sheet and cash flow that tie and balance, as a **3-way integrated model** with metrics and KPIs;
- a **5-year forecast** from the model drivers, plus a **monthly budget for the current year**;
- **base, upside and downside** scenarios, each with its **cash runway and funding need**;
- an export of the model to **Excel** and a short **PowerPoint** report.

Under CLAUDE.md §2.3, every number here comes from **pure Python on `Decimal`**, with golden-value tests. Agents (spec 005) choose drivers and write text; this spec computes.

**For Senus** (CLAUDE.md §3):

- historicals are **FY2024–FY2026**;
- the current year is **FY2027** (Jul 2026 to Jun 2027), and it gets the monthly budget;
- the forecast is **FY2027–FY2031**;
- the forecast opens from the **FY2026 audited closing balance sheet**.

The checks the brief names (the balance sheet balances, cash reconciles) run on **every** historical and forecast period, in **every** scenario.

### User stories

- **US-1:** As a **CFO**, I want the last three years rebuilt as tied statements with KPIs, so that the forecast starts from a base I trust.
- **US-2:** As a **CFO**, I want a 5-year forecast and a monthly FY2027 budget driven only by named drivers, so that changing an assumption changes the plan predictably.
- **US-3:** As an **investor or lender**, I want to see the cash runway and the funding need in each scenario, so that I can judge risk and how much capital is required.
- **US-4:** As a **CFO**, I want the whole model in Excel and a short deck, so that I can take it to the Board.

### Acceptance criteria

**Historicals (stage 3)**

- **AC-1:** `build_historicals(facts, periods) -> Statements`:
  - **Input:** for each period (FY2024–FY2026, or the periods an organisation's documents disclose), take the **preferred** fact per line item, consolidated basis first, and company basis only when no consolidated fact exists, recorded per line.
  - **Output:** a standard P&L, balance sheet and cash flow:
    - every line carries its fact ID;
    - a **derived** line (for example EBITDA = operating result + depreciation + amortisation) carries its formula and the fact IDs it uses;
    - a line nothing discloses is `not_disclosed`, never zero.

  *Verify:* golden test on a Senus fixture: FY2026 turnover 998,002, gross profit 819,647, closing cash 135,222, and FY2025 turnover 836,991.
- **AC-2:** **Historical checks**, stored as `passed`, `failed` or `not_run` with their tolerance (004 AC-8: the sum of printing uncertainties):
  - **balance sheet:** fixed assets + current assets + creditors due within one year = total assets less current liabilities; that total + creditors due after one year + provisions = net assets; net assets = equity;
  - **cash:** opening cash + net change = closing cash, and closing cash = balance-sheet cash;
  - **retained earnings:** opening retained earnings + profit for the period = closing retained earnings, within the tolerance plus any printed reserve movements. If the opening balance isn't disclosed, the check is `not_run`;
  - **P&L:** the subtotals sum.

  *Verify:* unit tests per check (pass, fail, not run).
- **AC-3:** **KPIs per historical period:**
  - revenue growth;
  - gross margin;
  - EBITDA and EBITDA margin;
  - operating margin;
  - net burn (operating plus investing cash flow);
  - cash runway in months (closing cash ÷ average monthly net burn);
  - current ratio;
  - debtor days;
  - creditor days;
  - net cash or debt;
  - revenue per customer and staff cost per head, where the counts are disclosed.

  Each KPI's formula is in `docs/metrics.md`. A KPI whose inputs aren't disclosed is `not_disclosed`, with the reason. *Verify:* golden tests on the hand-checked FY2026 values.

**Drivers (the contract with 005's Drivers agent)**

- **AC-4:** **The driver catalogue.** `app/domain/model/drivers.py` defines each driver: its code, unit, whether it's required, its plausible range, and whether it varies by year. **The required drivers:**

  | Code | Unit | Range | Notes |
  | --- | --- | --- | --- |
  | `revenue_method` | enum | `customers_arpa` or `growth` | `growth` when no customer count is disclosed |
  | `opening_customers` | count | ≥ 0 | needed for `customers_arpa` |
  | `customer_growth` | % per year | −50 to 300 | net of churn |
  | `arpa` | EUR per customer per year | > 0 | FY2027 value |
  | `arpa_growth` | % per year | −50 to 100 | |
  | `revenue_growth` | % per year | −50 to 300 | needed for `growth` |
  | `gross_margin` | % | 0 to 100 | |
  | `headcount` | count, at each year end | ≥ 0 | |
  | `cost_per_head` | EUR per year | > 0 | fully loaded |
  | `other_opex` | EUR per year | ≥ 0 | non-staff overheads, by year |
  | `capex_pct_revenue` | % | 0 to 50 | tangible |
  | `capitalised_development` | EUR per year | ≥ 0 | intangible additions |
  | `depreciation_rate` | % of opening tangible | 0 to 100 | |
  | `amortisation_rate` | % of opening intangible | 0 to 100 | |
  | `debtor_days` | days | 0 to 365 | |
  | `creditor_days` | days | 0 to 365 | |
  | `tax_rate` | % | 0 to 50 | 12.5% Irish trading rate as the default judgement |
  | `min_cash` | EUR | ≥ 0 | the floor used to size the funding need |

  **Optional drivers** (default 0 or flat):

  | Code | Unit |
  | --- | --- |
  | `seasonality` | 12 monthly weights summing to 1; flat if absent |
  | `opening_debt` | EUR |
  | `interest_rate` | % |
  | `debt_drawdown` | EUR per year |
  | `debt_repayment` | EUR per year |
  | `equity_raise` | EUR per year |

  *Verify:* unit tests on the catalogue (every code has a unit and a range; every required code is used by the engine).

**Forecast (stage 4)**

- **AC-5:** `forecast(opening: BalanceSheet, drivers, horizon) -> Model`:
  - **Granularity:** **monthly** for the current year (FY2027, 12 months) and **annual** for the next 4 years (FY2028–FY2031). FY2027's annual figures are the sum of its months, and its closing balance sheet is month 12's.
  - **Revenue:**
    - `customers_arpa`: average customers × ARPA. Customers grow at `customer_growth`, and ARPA grows at `arpa_growth` from FY2028;
    - `growth`: the prior year × (1 + `revenue_growth`);
    - FY2027's months are phased by `seasonality`.
  - **Costs:**
    - cost of sales = revenue × (1 − gross margin);
    - staff costs = average headcount × cost per head;
    - other opex comes from its driver.
  - **Operating items:**
    - depreciation and amortisation come from opening balances × rate;
    - interest = opening debt × rate;
    - tax = rate × taxable profit after losses carried forward (losses accumulate from FY2027; prior-year tax losses aren't modelled, recorded in `docs/assumptions.md`).
  - **Working capital:**
    - debtors = revenue × debtor days ÷ 365 (monthly: annualised revenue);
    - creditors = (cost of sales + other opex) × creditor days ÷ 365.
  - **Balance sheet lines held at their opening value:** stocks, other debtors, other creditors, provisions and share capital move only through drivers.
  - **Cash flow** (indirect method): profit + D&A − Δdebtors + Δcreditors − capex − capitalised development − tax paid + equity raised + debt drawdown − debt repayment = Δcash.

  *Verify:* golden test on a hand-built toy model (a small spreadsheet, worked by hand in `AI/evals/model/toy.xlsx` and in the test's comments).
- **AC-6:** **3-way integrity in every forecast period, monthly and annual, in every scenario:**
  - the balance sheet balances (net assets = equity) **exactly** (in `Decimal`, with no tolerance);
  - cash-flow closing cash = balance-sheet cash;
  - retained earnings roll forward by profit.

  A failure is a bug. It is stored as a `failed` check and fails the stage, never hidden. *Verify:* parametrised tests over 50 seeded random driver sets within their ranges, asserting all three checks.
- **AC-7:** **Overrides recompute.** Changing a driver (005 AC-13) and calling `forecast` again gives the new model in under 200 ms for 3 scenarios. The model is stored as a new `model_runs` row, keyed by a hash of its inputs. *Verify:* a timing test; an API test that an override changes FY2027 revenue as expected.

**Scenarios, runway and funding (stage 5)**

- **AC-8:** `apply_adjustments(base_drivers, adjustments) -> drivers`:
  - **Adjustment kinds:** `multiply`, which scales the value (for example `customer_growth × 0.5`), or `add`, which adds to it (for example `gross_margin + 2pp`).
  - **Range checks:** the result is checked against the driver's range. A result out of range is rejected, and the rejection is returned to the agent.

  The three scenarios are `base`, `upside` and `downside`. *Verify:* unit tests.
- **AC-9:** **Runway and funding need**, for each scenario:
  - **The monthly cash path:** FY2027's months, then FY2028–FY2031 spread linearly within each year (an assumption, recorded in `docs/assumptions.md`).
  - **Runway:** the number of months from 1 Jul 2026 until cash first falls below zero, **excluding** planned equity raises and drawdowns. "> 60 months" if it never does.
  - **Funding need:** the largest shortfall below `min_cash` over the horizon, **including** planned financing, plus the month it first occurs.

  *Verify:* golden tests on toy paths (never negative; negative in month 7; recovers after a raise).

**Exports**

- **AC-10:** **Excel export** (`openpyxl`) of the current approved model. The sheets:
  - **Cover:** the organisation, the plan, each stage's approval (who and when), the scenario list and the generation time;
  - **Drivers:** per scenario, with the basis, rationale, source citation (document, page, snippet) and override marker;
  - **Historicals:** P&L, balance sheet and cash flow, FY2024–FY2026, with the KPIs;
  - **Forecast (one sheet per scenario):** annual FY2027–FY2031;
  - **Monthly FY2027:** base;
  - **Scenarios:** a comparison (revenue, EBITDA, closing cash, lowest cash, runway, funding need);
  - **Checks:** every check, with its status;
  - **Sources:** every fact used, with its document, page and snippet.

  Amounts are numbers, not text, in a `#,##0;(#,##0)` format. **Stretch:** Forecast cells as live formulas that reference Drivers. *Verify:* a test that reloads the file, checks the sheet names and that FY2027 base revenue equals the model, and checks that the BS check row is all `passed`.
- **AC-11:** **PPTX report** (`python-pptx`, 16:9):
  - **Slides:** at most 4, built from 005's Report agent text, which has passed the number check:
    1. summary and key assumptions;
    2. historical performance and the base forecast, with a native chart;
    3. the scenarios compared: runway, funding need, and a cash chart;
    4. risks and sensitivities.
  - **Footer:** each slide's footer names the plan, the scenario set and the generation date.

  One shared `format_figure()` formats every number in the deck **and** in the number check (005 AC-11). *Verify:* a test that reloads the deck, counts slides (4 or fewer) and finds the chart objects; a test that `format_figure` gives a single display per value.

**Validation evidence**

- **AC-12:** `docs/validation.md` records:
  - the historical checks on the Senus corpus, with their status;
  - the 3-way integrity results across the three scenarios;
  - the golden tests;
  - a manual tie-out of the exported Excel against the audited FY2026 statements.

  `docs/assumptions.md` lists every modelling simplification in this spec. *Verify:* the documents, in the submission PR.

### Out of scope, and what is cut first

- **Out of scope:**
  - deferred tax;
  - tax losses before FY2027;
  - FX;
  - multiple entities or eliminations (consolidated figures are used as printed);
  - covenant tests;
  - DCF or valuation;
  - monthly figures after FY2027.
- **Cut first, in this order** (CLAUDE.md §8):
  1. live Excel formulas (values only);
  2. seasonality (flat phasing);
  3. the charts in the PPTX (tables instead);
  4. the KPIs beyond growth, margins, burn, runway and the working-capital days.
- **Never cut:**
  - the 3-way checks;
  - golden tests;
  - runway and funding need;
  - the Excel and PPTX files.

## Design

### 1. Modules (`backend/src/app/domain/model/`, no I/O)

| Module | Role |
| --- | --- |
| `types.py` | `Period`, `Line` (code, `Decimal` value or `NotDisclosed`, sources), `Statements`, `Model`, `Check` |
| `historicals.py` | AC-1 to AC-3 |
| `drivers.py` | The catalogue and range checks (AC-4); `apply_adjustments` (AC-8) |
| `forecast.py` | AC-5 and AC-6 |
| `runway.py` | AC-9 |
| `formatting.py` | `format_figure()` |

`app/services/exports/{excel.py, pptx.py}` render a `Model` to bytes (AC-10, AC-11). They are pure apart from the clock, which is passed in.

All arithmetic uses `Decimal`, with a context of 28 digits and `ROUND_HALF_EVEN`. Values are rounded only at display (whole euro in tables). Values never pass through floats, including in JSON: values are serialised as strings.

### 2. Data model (in migration `0003`, alongside 005)

```mermaid
erDiagram
  plans ||--o{ model_runs : has
  stage_runs ||--o{ model_runs : produced
  model_runs { uuid id PK; uuid plan_id FK; uuid stage_run_id FK; text kind; text scenario; text inputs_hash; jsonb outputs; jsonb checks; bool is_current; timestamptz created_at }
```

- **`kind`:** `historicals` or `forecast`.
- **`outputs`:** the serialised `Statements` or `Model`, with values as strings.
- **Current runs:** a partial unique index on `(plan_id, kind, scenario) WHERE is_current`.

### 3. 3-way logic per period

```mermaid
flowchart LR
  D[drivers] --> PL[P&L: revenue → COGS → GP → opex → EBITDA → D&A → EBIT → interest → tax → profit]
  PL --> RE[retained earnings += profit]
  D --> WC[debtors, creditors from days]
  D --> FA[fixed assets: opening + capex + cap. dev − D&A]
  PL --> CF[cash flow: profit + D&A − ΔWC − capex − cap.dev + financing]
  WC --> CF
  CF --> CASH[closing cash]
  CASH --> BS[balance sheet]
  FA --> BS
  WC --> BS
  RE --> BS
  BS --> CHK{assets − liabilities = equity?<br/>CF cash = BS cash?}
```

The opening balance sheet comes from the approved historicals. Its lines map to the forecast layout as follows:

- tangible and intangible fixed assets map directly;
- trade debtors map to debtors, and the rest of debtors goes to other debtors;
- creditors due within one year become trade creditors and other creditors. The split uses the printed trade creditors note where it's disclosed; otherwise everything is other creditors, which is held flat, recorded as an assumption;
- debt comes from `opening_debt`.

### 4. Test plan

- **Golden tests:**
  - Senus historicals (AC-1 to AC-3), from a facts fixture checked by hand;
  - a toy forecast (AC-5);
  - runway paths (AC-9).
- **Property-style tests:** 50 seeded random driver sets per scenario kind, checking the AC-6 integrity.
- **Export tests:** reload the files with `openpyxl` and `python-pptx` and assert their structure and values.
- **No LLM calls anywhere in this spec.**

## Tasks

The groups are Linear issues `[S3]` or `[S4] 006 G<k>`.

### G1: Historicals and KPIs (AC-1 to AC-3): Sun 13 Dec

- [ ] T1 `types.py` and `historicals.py`, with the checks, the KPIs and `docs/metrics.md`. *Test:* Senus golden tests, and per-check unit tests.

### G2: Drivers and forecast (AC-4 to AC-7): Tue 15 Dec

- [ ] T2 The driver catalogue and range checks. *Test:* catalogue tests.
- [ ] T3 `forecast.py`, monthly FY2027 plus annual FY2028–FY2031, with integrity checks and `model_runs` persistence. *Test:* the toy golden test, the seeded integrity tests, the recompute timing.

### G3: Scenarios, runway, funding (AC-8, AC-9): Wed 16 Dec

- [ ] T4 `apply_adjustments` and `runway.py`. *Test:* AC-8 and AC-9 unit tests.

### G4: Excel export (AC-10): Thu 17 Dec

- [ ] T5 `exports/excel.py` and the endpoint. *Test:* the reload test.

### G5: PPTX and validation records (AC-11, AC-12): Thu 17 to Sat 19 Dec

- [ ] T6 `formatting.py`, `exports/pptx.py` and the endpoint. *Test:* the reload test, and the formatting tests.
- [ ] T7 `docs/validation.md` and `docs/assumptions.md` entries. **Founder:** tie the Excel out against the audited FY2026 statements.

## Verification

_Filled in as the ACs are met: AC → evidence._
