# Validation

How the platform's outputs were checked, and what the checks found (CLAUDE.md §2.3, §10). The README's "How outputs were validated" section is built from this file.

## How to add an entry

- Add results to the matching section. Each entry gives the date, what was checked, the method (test name, command or hand check), the result, and a link to the evidence (PR, build or issue).
- Record failures and surprises as well as passes. A finding the pipeline is expected to raise belongs here before it is raised.
- Numbers come from the database or a source document page, never from memory.

## 1. Accounting checks (spec 004 AC-8)

Automated checks run on every extracted statement. They are filled in by the first full corpus run (SEN-56).

**Hand check, 3 Dec 2026** (FY2026 annual report and preliminary results; read by eye before the pipeline existed):

| Check | Figures | Result |
| --- | --- | --- |
| Turnover − cost of sales = gross profit (FY2026) | 998,002 − 178,355 = 819,647 | Holds |
| Cash-flow adjustments sum to the printed subtotal (FY2026) | sum of 9 lines = (696,806) | Holds |
| Operating cash flow subtotal (FY2026) | (696,806) − 284,528 + 2,435,102 = 1,453,768 | Holds |
| Cash-flow closing cash = balance-sheet cash (FY2026) | 135,222 = 135,222 | Holds |
| FY2025 turnover matches the brief | 836,991 (FY2025 accounts p10; FY2026 reports' comparatives) | Holds |

## 2. Cross-document checks (spec 004 AC-9)

- **Expected agreement:** the FY2026 preliminary results against the audited FY2026 annual report. They matched line for line on 3 Dec.
- **Expected finding:** the H1 FY2026 release's highlights give HY25 gross profit as "€272.0k", but its own table prints 272,331. That's outside the one-unit tolerance for a truncated highlight. If the pipeline's run doesn't raise this, AC-9 isn't met.

## 3. Extraction accuracy (spec 004 AC-14)

The eval against hand-checked golden figures (`AI/evals/extraction/golden.yaml`): recall, exact-value accuracy and provenance pass rate per document and overall, plus the run's cost. *To be filled in by SEN-56.*

## 4. Deploy and recovery drills (spec 003)

The SSM read-scope check (AC-3), the rollback and restore drill (AC-12), and the nightly-dump restore (AC-13). *To be filled in by SEN-50 and SEN-51.*

## 5. CI (spec 002)

The pipeline's own verification: recovery cases, timings and failure diagnosis. Recorded in `specs/002-jenkins-ci/requirements.md` §Verification (SEN-40).
