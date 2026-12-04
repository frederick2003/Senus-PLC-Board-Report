# Metrics

Every metric the Board Report shows: its definition, its formula over canonical line items (spec 004 Design §3), and whether the documents support it. Metrics are pure Python functions with golden-value tests (CLAUDE.md §2.2). Spec 005 implements them and fills in the formulas below.

## How to add or change a metric

1. Add a row to the table for its area: the name, the formula over line-item codes, the periods it can be computed for, and its status.
2. **Status** is one of:
   - **computable**;
   - **not meaningful**: computable, but misleading (e.g. a ratio over a negative base), with the reason;
   - **not disclosed**: the data doesn't exist, with a reference to `docs/assumptions.md`.
3. The function's docstring repeats the formula. A golden-value test uses a hand-checked figure from `docs/validation.md`.
4. If the formula changes, record why in the row's notes.

**Periods available:** FY2024, FY2025 and FY2026 (financial years to 30 June), plus H1 FY2025 and H1 FY2026 (six months to 31 December). Balance-sheet items are taken at each period's end.

## Growth and revenue

| Metric | Formula (draft) | Periods | Status |
| --- | --- | --- | --- |
| Revenue growth, YoY | `turnover[t] / turnover[t-1] − 1` | FY2025, FY2026; H1 FY2026 against H1 FY2025 | computable |
| Revenue growth, MoM | — | — | not disclosed (ND-1) |
| Customer accounts | `customer_accounts` | FY2025 | computable for FY2025 only (ND-3) |
| Revenue by channel | `revenue_share_enterprise` / `_independent` / `_rd` | FY2025 | computable for FY2025 only (ND-3) |
| Bookings | — | — | not disclosed (ND-2) |
| Senus 2030 progress | CAGR of `turnover` from the FY2025 base against the ≥50% target | FY2026 | computable |

## Profitability

| Metric | Formula (draft) | Periods | Status |
| --- | --- | --- | --- |
| Gross margin | `gross_profit / turnover` | all | computable |
| Operating margin | `operating_profit / turnover` | all | computable |
| EBITDA | `operating_profit + depreciation + amortisation` (the cash flow's add-backs, stored positive) | years with a cash-flow statement | computable |
| EBITDA margin | `EBITDA / turnover` | as EBITDA | computable |
| Cost breakdown | `cost_of_sales`, `administrative_expenses`, `distribution_costs` as shares of `turnover` | all | computable |

## Cash and liquidity

| Metric | Formula (draft) | Periods | Status |
| --- | --- | --- | --- |
| EBITDA to free-cash-flow bridge | EBITDA → working capital → interest → tax → capex | FY2025, FY2026 | computable |
| Cash runway | `cash / average monthly operating cash burn` | at each period end | computable; the formula's averaging period is decided in 005 |
| Working capital | `net_current_assets` (printed as "Net Current (Liabilities)/Assets") | at each period end | computable |

## Solvency and leverage

| Metric | Formula (draft) | Periods | Status |
| --- | --- | --- | --- |
| DSCR | `EBITDA / −(interest_paid + loan_repayments)` (gross repayments only; both are outflows, stored negative) | FY2025, FY2026 | not meaningful while EBITDA is negative (ND-5); H1 FY2026 not disclosed (ND-4) |
| Net debt | borrowings − `cash` | where borrowings are printed | to be confirmed in 005 |

## Returns

| Metric | Formula (draft) | Periods | Status |
| --- | --- | --- | --- |
| ROCE | `operating_profit / total_assets_less_current_liabilities` | FY2025, FY2026 (FY2024 if the FY2025 accounts' comparative column prints it) | not meaningful while the operating result is a loss |
