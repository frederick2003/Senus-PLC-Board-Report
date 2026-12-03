# Assumptions and "not disclosed" metrics

Every assumption the platform makes, and every metric it can't compute at the disclosed granularity, with the reason (CLAUDE.md §2.5). The README's "Assumptions" section and the UI's "not disclosed" tooltips are built from this file, so an entry should be true, sourced and short.

## How to add an entry

1. Pick the section below. If a metric can't be computed, add it to **Not disclosed**, never estimate it.
2. Give the entry an ID in that section (`A-n` or `ND-n`), and don't renumber existing ones.
3. Write:
   - what is assumed or missing;
   - **why**, with the source: a document id from `data-catalog.yaml` with its page, an ADR, or a spec;
   - where it shows in the product (metric, tab or finding), if anywhere.
4. When an assumption stops holding, strike it through and add a dated line saying what replaced it. Don't delete it.

## Data and sources

- **A-1: Senus PLC, Senus Limited and ADF Farm Solutions Limited are one company.** It is one legal entity (Irish reg. no. 605800) under three successive names. Figures from documents in any of those names are the same entity's. *Source:* `data-catalog.yaml` entities, from the Information Document §4.1.3.
- **A-2: Group figures come from consolidated statements; company-only figures are never used as group figures.** The FY2025 and FY2026 accounts each contain both kinds (`basis: mixed`). The re-registration balance sheet of 8 Dec 2025 is company-only. *Source:* `data-catalog.yaml` `statements`, read 3 Dec 2026.
- **A-3: Version and precedence follow the catalogue's rules, not file names.** Audited and final beats unaudited and preliminary, and a disagreement is shown as a finding. *Source:* `data-catalog.yaml` precedence rules 1–4.
- **A-4: The FY2026 annual report is audited**, with an unmodified opinion under FRS 102 (pp. 8–9). It therefore outranks the unaudited FY2026 preliminary results, whose statements match it line for line. *Source:* read by eye on 3 Dec 2026.
- **A-5: The re-registration balance sheet (8 Dec 2025) is not treated as audited.** It carries an auditor's *special report* for the re-registration as a PLC, not a full audit opinion. *Source:* its p. 5.
- **A-6: Press-release highlights are truncated, not rounded,** to €k or €m (836,991 is printed "€836k"). Checks treat a highlight as accurate to within one full printed unit. *Source:* the FY2026 preliminary results and H1 FY2026 release, page 1.
- **A-7: Source documents are sent to Anthropic's API for extraction**, outside AWS. They are Senus's published investor documents, so no confidential data leaves the company. *Source:* ADR-0010.

## Extraction limits

- **A-8: A value's column can't always be proved.** Where a page keeps its row layout (text-layer rows, OCR'd tables), code checks that each value sits in its period's column. Where the layout is lost (e.g. the FY2026 preliminary results' company balance sheet, p10), the fact is loaded with `column_checked = false`. Two checks are **partial safeguards only**. The accounting checks can still pass if a whole statement's values sit in the wrong column. The next year's printed comparatives may not be published yet. So every fact with `column_checked = false` is listed by `app.cli report` for **manual verification** against the page, and the result is recorded in `docs/validation.md`. *Source:* spec 004 AC-7.

## Not disclosed

Metrics from the brief that the documents can't support. The UI shows "not disclosed", with these reasons.

- **ND-1: Month-on-month growth.** The documents report full years and half-years only (FY2024–FY2026, H1 FY2025, H1 FY2026); there is no monthly data.
- **ND-2: Bookings.** No document reports bookings. The H1 FY2026 release's "pipeline deals of approx. €700k … closed" is a narrative pipeline figure, not bookings, so it isn't used as bookings.
- **ND-3: Customers and channels after FY2025.** Customer accounts (138: 36 Enterprise, 98 Independent, 4 R&D) and revenue by channel (69% / 4% / 27%) are disclosed for FY2025 only (Information Document, p. 12). FY2026 gives only "14 Senus ERA clients".
- **ND-4: H1 FY2026 debt service.** The H1 release prints only a net "Receipt / (Repayment) of loans", not gross repayments, so its debt-service coverage isn't computed. FY2025 and FY2026 print gross repayments.
- **ND-5: EBITDA-based ratios are "not meaningful" rather than not disclosed.** EBITDA is negative in every period, so ratios such as DSCR are computed but shown as not meaningful, with the reason. *(Status to confirm with spec 005's metrics.)*
