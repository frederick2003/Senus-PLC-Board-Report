# Sprint 4: Board Report, AI and submission

| | |
| --- | --- |
| **Dates** | Mon 14 – Sun 20 Dec 2026 (Mon 21 Dec is buffer for submission only) |
| **Goal** | A CEO logs in to the live URL and sees the Board Report: growth, profitability, cash and liquidity, every figure drilling down to its source, validation findings visible, and grounded AI commentary citing figure IDs. The README, validation write-up and demo video are done, and the project is submittable by **Sun 20 Dec**. |
| **Status** | **Proposed** 3 Dec 2026 at the re-plan (SEN-45). The founder confirms at the Sprint 3 close |
| **Linear** | Team document "Sprint 4: Board Report, AI and submission"; issues prefixed `[S4]` |

**Entry conditions (from Sprint 3):**
- the corpus is extracted and validated;
- the live URL works;
- spec 005 is Approved.

**Fixed dates:**
- feature freeze **Fri 18 Dec** (deploy that day);
- docs **Sat 19 Dec**;
- demo recorded and uploaded **Sun 20 Dec**.

After Friday's freeze, **code** merges only as fixes. Documentation-only PRs (README, `docs/`, demo script) keep merging into `dev` on Sat and Sun, because they change nothing that is deployed. A final docs-only `dev` → `main` merge on **Sun 20 Dec** puts them on the default branch that assessors read; no redeploy is needed. If a doc PR touches anything else, it follows the fix-only rule.

## Committed

| ID | Item | Type | Linear | Status |
| --- | --- | --- | --- | --- |
| 005 | Board Report (**Mon–Wed**): metrics module with golden tests; `/reports`, `/metrics`, `/documents` and `/findings` endpoints with regenerated frontend types; JWT login with a seeded CEO account (ADR-0004); dashboard tabs per metric area, period selector, drill-down to the source snippet and page, findings view, "not disclosed" states | Spec | Project 005 | Not started |
| 006 | AI layer (**Wed–Thu**): spec approved Tue; grounded commentary per metric area citing figure IDs; then Q&A with citations; ADR-0006 if Q&A goes ahead | Spec | Project 006 (to create), SEN-25 | Not started |
| REL | Release (**Fri**): `dev` → `main`, deploy, Playwright smoke on the live URL, freeze | Chore | (to create) | Not started |
| DOC | Submission docs (**Sat**): README (architecture, technologies, AI-assisted workflow, assumptions, validation), `docs/assumptions.md`, `docs/validation.md`, `docs/metrics.md`, optional one-page write-up | Chore | SEN-21 and (to create) | Not started |
| DEMO | Demo (**Sun**): script, recording, YouTube upload, submission links checked | Chore | (to create) | Not started |

## Cut order if we slip (CLAUDE.md §8)

1. Q&A and embeddings (ADR-0006 stays deferred).
2. The solvency and returns tabs, shown as "not disclosed" with reasons in `docs/assumptions.md`.
3. PDF export, replaced by a print view.
4. Playwright on the deployed URL, replaced by a curl smoke test.
5. The one-page write-up.

Never cut: provenance and drill-down, the validation findings view, the golden-tested metrics, the live deploy, the README sections the brief requires.

## Risks

| Risk | Mitigation |
| --- | --- |
| UI polish eats the AI and docs days | The dashboard uses one chart component and one table pattern across tabs. Polish happens only after Thursday's features land |
| Commentary isn't grounded well enough | Figure IDs are required in the output schema. Claims without a citation are rejected and logged |
| A last-minute deploy breaks | The live URL has existed since Sprint 3, and every merge to `main` is deployed and smoke-tested |

## Daily log

- **Mon 14 Dec:**
- **Tue 15 Dec:** (spec 006 approved)
- **Wed 16 Dec:** (mid-sprint check)
- **Thu 17 Dec:**
- **Fri 18 Dec:** (feature freeze, release)
- **Sat 19 Dec:** (docs)
- **Sun 20 Dec:** (demo recorded)

## Sprint review

_After submission: outcome per item, evidence links._

## Retro

- **Keep:**
- **Change:**
- **Try:**
