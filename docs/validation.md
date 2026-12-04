# Validation

How the platform's outputs were checked, and what the checks found (CLAUDE.md §2.3, §10). The README's "How outputs were validated" section is built from this file.

## How to add an entry

- Add results to the matching section. Each entry gives the date, what was checked, the method (test name, command or hand check), the result, the source (document id from `data-catalog.yaml`, with page), and a link to the evidence (PR, build or issue).
- Record failures and surprises as well as passes. A finding the pipeline is expected to raise belongs here before it is raised.
- Numbers come from the database or a source document page, never from memory.

## 1. Accounting checks (spec 004 AC-8)

Automated checks run on every extracted statement. They are filled in by the first full corpus run (SEN-56).

**Hand check, 3 Dec 2026**, done by eye before the pipeline existed. The method and the pages read are recorded in [`docs/ai-workflow.md`](ai-workflow.md) ("Specs 003 and 004, ADR-0011, and the document reading pass") and on PR [#41](https://github.com/frederick2003/Senus-PLC-Board-Report/pull/41). The documents themselves are in `data/`, which is git-ignored.

| Check | Figures | Source | Result |
| --- | --- | --- | --- |
| Turnover − cost of sales = gross profit (FY2026) | 998,002 − 178,355 = 819,647 | `fy2026-annual-report` p11; `fy2026-preliminary-results-pr` p8 | Holds |
| Cash-flow adjustments sum to the printed subtotal (FY2026) | sum of 9 lines = (696,806) | `fy2026-annual-report` p17; `fy2026-preliminary-results-pr` p12 | Holds |
| Operating cash flow subtotal (FY2026) | (696,806) − 284,528 + 2,435,102 = 1,453,768 | `fy2026-annual-report` p17 | Holds |
| Cash-flow closing cash = balance-sheet cash (FY2026) | 135,222 = 135,222 | `fy2026-annual-report` pp13, 17 | Holds |
| FY2025 turnover matches the brief | 836,991 | `fy2025-consolidated-financial-statements` p10; `fy2026-annual-report` p11 (comparative) | Holds |

## 2. Cross-document checks (spec 004 AC-9)

- **Expected agreement:** the FY2026 preliminary results (`fy2026-preliminary-results-pr` pp8–12) against the audited FY2026 annual report (`fy2026-annual-report` pp11–17). They matched line for line on 3 Dec; evidence as above.
- **Expected finding:** the H1 FY2026 release's highlights give HY25 gross profit as "€272.0k" (`h1-fy2026-results-pr` p1), but its own table prints 272,331 (p5). That's outside the one-unit tolerance for a truncated highlight. If the pipeline's run doesn't raise this, AC-9 isn't met. Recorded in spec 004 AC-9.

## 3. Extraction accuracy (spec 004 AC-14)

The eval against hand-checked golden figures (`AI/evals/extraction/golden.yaml`): recall, exact-value accuracy and provenance pass rate per document and overall, plus the run's cost. *To be filled in by SEN-56.*

## 4. Deploy and recovery drills (spec 003)

The SSM read-scope check (AC-3), the rollback and restore drill (AC-12), and the nightly-dump restore (AC-13). *To be filled in by SEN-50 and SEN-51.*

## 5. CI (spec 002)

The pipeline's own verification: recovery cases, timings and failure diagnosis. Recorded in `specs/002-jenkins-ci/requirements.md` §Verification (SEN-40).

### Flaky gates under host load (SEN-44, 4 Dec 2026)

**What:** the Frontend gate once failed `app/error.test.tsx` at Vitest's 5 s limit (Jenkins PR-35 #4, 1 Dec).

**Method:**
1. Read 28 Jenkins build logs. In every slow build, every step slowed together: `tsc` took 40–50 s against 5–8 s in fast builds.
2. Ran the real CI stage images, with each workspace on a Docker volume, as Jenkins does. First the frontend gate alone, then two pipelines' gates at once (2 × backend + frontend), sampling the VM's memory and pressure-stall figures every 5 s.

| Condition | Frontend `tsc` | Vitest total | `error.test.tsx` | Backend gate | Peak CPU stall |
| --- | --- | --- | --- | --- | --- |
| Frontend gate alone | 5.6–5.8 s | 3.4–4.1 s | 0.2–0.3 s | 19 s (alone) | low |
| Under load, before the fix (2 rounds) | 28–30 s | 37–54 s | 0.7–2.4 s | 92–105 s; **readiness test failed (503) twice** | 63% |
| Under load, after the fix (3 rounds) | 8–22 s | 12–22 s | 0.26–0.60 s | 26–42 s; 37/37 passed | 28–50% |

**Cause:** CPU contention on the shared Docker VM, with memory reclaim and swap as a secondary factor. It slows every step 5–15×. Any test with a fixed wall-clock deadline fails in the tail: Vitest's 5 s per-test limit, and the app's 2 s database-ping budget in the readiness integration test.

**Fix:** commit `aca4948`:
- in CI, Vitest gets a 20 s per-test limit and at most 2 workers;
- `CI=true` is set for the Frontend stage only;
- the readiness test that checks reachability gets a 10 s ping budget. The timeout path keeps its own test.

**Result:** all 12 gate runs (3 rounds × 4 gates) passed under load. The worker cap also removes some self-inflicted contention, so the after-fix rounds were less loaded. The larger budgets add headroom; this run didn't test how close a test gets to 20 s.
