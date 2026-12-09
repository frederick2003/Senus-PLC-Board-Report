# Sprint 4: The plan end to end, freeze, submit

| | |
| --- | --- |
| **Dates** | Mon 14 – Sun 20 Dec 2026, then Mon 21 – Tue 22 Dec for the demo and submission |
| **Goal** | A CFO can log in on the live URL, upload documents, and run all six stages, approving each, with drivers that cite their sources and can be overridden. They can switch between base, upside and downside (each with runway and funding need) and download the Excel model and the PPTX report. Features freeze at the **end of Fri 18 Dec**; docs are done by Sun 20; the demo is recorded Mon 21; **submit Tue 22 Dec** |
| **Status** | **Proposed** 9 Dec 2026 (SEN-58). The founder confirms it at the Sprint 3 close |
| **Linear** | Team document "Sprint 4: The plan end to end" (to create); issues prefixed `[S4]` |

Replaces the Sprint 4 proposed on 3 Dec ("Board Report, AI and submission"), which the 9 Dec brief superseded.

**After the freeze (end of Fri 18 Dec):**

- **Code** merges only as fixes.
- Documentation-only PRs (the README, `docs/`, the demo script) keep merging into `dev`, because they change nothing that is deployed.
- A final docs-only `dev` → `main` merge on **Mon 21 Dec** puts them on the default branch that assessors read.
- A doc PR that touches anything else follows the fix-only rule.

## Committed

| ID | Item | Type | Linear | Day |
| --- | --- | --- | --- | --- |
| Carried | Anything left from Sprint 3 | — | — | Mon 14 first |
| 005 G4 | Drivers agent, citation and range rules, overrides, Drivers review panel | Spec | — | Mon 14 |
| 006 G2 | Driver catalogue, forecast engine (monthly FY2027 plus annual to FY2031), 3-way integrity | Spec | — | Tue 15 |
| 006 G3 + 005 G5 (T10, T11) | Scenarios, runway and funding; the scenario agent; Historicals and Forecast panels; the switcher and cash chart | Spec | — | Wed 16 |
| 006 G4–G5 + 005 G5 (T12) | Excel export; PPTX; the report agent with the number check | Spec | — | Thu 17 |
| 005 G6 | Playwright happy path, UI states, deploy. **Freeze at the end of the day** | Spec | — | Fri 18 |
| Docs | `docs/validation.md`, `docs/assumptions.md`, `docs/metrics.md`; real-LLM run through every stage (cost confirmed) | Chore | — | Sat 19 |
| README | Architecture, agent design, technologies, AI workflow (`docs/ai-workflow.md`), assumptions, validation; the one-page write-up | Chore | — | Sun 20 |
| Submit | Record the demo and upload to YouTube (Mon 21); final deploy; **submit (Tue 22)** | Chore | — | Mon 21 – Tue 22 |

## Stretch

| ID | Item | Notes |
| --- | --- | --- |
| BLK | BLK Global as a second organisation, through upload | Only after the freeze is safe; cut 2 in CLAUDE.md §8 |
| Excel formulas | Live formulas in the Forecast sheets | Cut 3 |

## Risks

| Risk | Mitigation |
| --- | --- |
| The engine's 3-way logic has a subtle imbalance | Exact `Decimal` checks in every period, with seeded random driver tests (006 AC-6) from day one |
| Agents propose weak or uncited drivers | Code refuses them through the tool and returns the reason; the person overrides; the "management judgement" badge is shown openly |
| Too little time for docs and the demo | Hard freeze at the end of Fri 18; a script for the demo drafted on Sat 19 |

## Daily log

- **Mon 14 Dec:**
- **Tue 15 Dec:**
- **Wed 16 Dec:**
- **Thu 17 Dec:**
- **Fri 18 Dec:** (freeze at the end of the day)
- **Sat 19 Dec:**
- **Sun 20 Dec:**
- **Mon 21 Dec:** (demo)
- **Tue 22 Dec:** (submit)

## Sprint review

_After submission: the outcome per item._

## Retro

- **Keep:**
- **Change:**
- **Try:**
