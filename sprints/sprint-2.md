# Sprint 2: Ship CI, catalogue the corpus, plan ingestion

| | |
| --- | --- |
| **Dates** | Mon 30 Nov – Sun 6 Dec 2026 |
| **Goal** | Spec 002 ships: the `Jenkins` check is required, documented and signed off. The corpus is catalogued, and the decisions that block ingestion are recorded. Spec 004 (ingestion and parsing) is approved, so its tasks can start. |
| **Status** | **Confirmed** 1 Dec 2026 by the founder, as proposed (SEN-43). Proposed at the Sprint 1 close |
| **Linear** | Team document "Sprint 2: Ship CI, catalogue the corpus, plan ingestion"; issues prefixed `[S2]` |

Sprint 1's retro says to put corpus and decision work **before** a spec's tasks, because the ADRs and chores lost to spec 002 two sprints running. So C-1, ADR-0005 and ADR-0006 lead this sprint. Spec 002 needs only T10 and T11 now; T9 is in review. Spec 004 is committed only as far as an approved spec.

**Sizing.** Sprint 1 finished about 8 spec tasks and 4 ADRs in four working days, and nothing outside its spec. This sprint commits 3 spec tasks, 2 ADRs, 3 small chores, 1 founder step and one spec taken to Approved. That is about the same volume, spread across the work that slipped.

## Committed

Carried over from Sprint 1 first, in the suggested order.

| ID | Item | Type | Linear | Status |
| --- | --- | --- | --- | --- |
| C-1 | Document catalogue `data-catalog.yaml` for all source files. **First:** it blocks spec 004 | Chore | SEN-20 | In review (catalogue written and verified against `data/`) |
| ADR-0005 | Background jobs: SQS + worker vs in-process | ADR | SEN-24 | Not started (carried) |
| ADR-0006 | Embedding model and vector store | ADR | SEN-25 | Not started (carried) |
| 002 | Jenkins CI: T9 ruleset (in review, PR #35, applied 1 Dec), T10 runbook and docs (SEN-39), T11 sign-off (SEN-40); then Project 002 Completed | Spec | Project 002 (milestone `Sprint 2`) | T0–T8 done (9/12). T9 in review |
| C-4 | Request Bedrock model access (Claude + embeddings) and set an AWS billing alarm. **Founder step, scheduled for Wed 2 Dec** (open since Sprint 0) | Chore | SEN-28 | Not started (carried) |
| C-2 | Docs skeletons (`assumptions`, `validation`, `metrics`) | Chore | SEN-21 | Partly done (carried) |
| C-5 | Gitignore the local `.claude/` folder (from the T8 audit) | Chore | SEN-42 | Not started (carried) |
| 004 | Ingestion and parsing: `requirements.md` → `design.md` → `tasks.md`, **approved**. The Linear Project is created when the requirements draft starts | Spec | Project 004 (to create) | Not started (was Sprint 1 stretch) |

## Stretch

| ID | Item | Notes |
| --- | --- | --- |
| 004 T1 | The first spec 004 task, once the spec is approved | Only if everything above is done |
| ADR-0003 | IaC tool: Terraform vs CDK (SEN-22) | Blocks spec 003 (AWS foundation) |
| ADR-0004 | Auth: Cognito vs app-managed JWT (SEN-23) | Needed by the Board Report UI sprint |

## Roadmap

**Decided 1 Dec (founder): the roadmap shifts one more sprint.** CLAUDE.md §8 had Sprint 2 as ingestion and parsing implemented, plus the AWS foundation, but this sprint only gets ingestion to an approved spec. Ingestion and parsing (and the AWS foundation) move to Sprint 3, every later sprint moves a week, and submission is now Sprint 8, the week of 11 Jan 2027. The brief gives no deadline. CLAUDE.md §8 is updated.

## Out of scope this sprint

Extraction, metrics, auth implementation, any AWS resources or deploys, except the billing alarm in C-4.

## Risks

| Risk | Mitigation |
| --- | --- |
| **The `Jenkins` check is now required (T9).** With Jenkins down, nothing merges | Start the stack before merging. The founder-only CI bypass (CLAUDE.md §9, ADR-0007) covers a Jenkins that can't start. T10's runbook documents both |
| Bedrock model access is still not requested (since Sprint 0). It blocks Sprint 3's extraction | C-4 is scheduled for a specific day (Wed 2 Dec) |
| Spec 004 depends on the corpus catalogue | C-1 goes first |
| The ADRs and chores lose to spec work again (Sprint 0 and Sprint 1 retros) | They are ordered first, and the mid-sprint check on **Thu 3 Dec** is held this time |
| The required check's context is only the name `Jenkins`. Any app that can post a check or status could satisfy it | The founder chose on 1 Dec to pin it to the GitHub App, and to add deletion, force-push and PR-only rules, on PR #35 |

## Daily log

- **Mon 30 Nov:** no progress (no session).
- **Tue 1 Dec:** The founder made the repo public, so T8 (SEN-34) is Done. T9 (SEN-38) implemented: `ci/github/ruleset.json` and an idempotent `apply-ruleset.sh`, applied after founder confirmation. A red check is `BLOCKED`, and T4's orphaned `queued` runs don't block. PR #35 opened. Sprint 1 closed, and this sprint proposed (PR #37), then **confirmed by the founder as proposed**. The roadmap shifts one sprint (submission in the week of 11 Jan). The founder also chose to harden the ruleset on #35: block deletion and force-push, require PRs, and pin the check to the App.
- **Tue 1 Dec (later):** #35 and #37 merged after CodeRabbit's review summaries were answered too. C-1 (SEN-20) written: `data-catalog.yaml` with 18 documents, 1 duplicate and 2 exclusions, every hash and format verified. Findings that change spec 004:
  - 4 key PDFs are scans with no text layer, including the FY2026 annual report;
  - 4 `.docx` files are really PDFs;
  - "ADF Farm Solutions", "Senus Limited" and "Senus PLC" are one company;
  - the "FINAL-APPROVED" results notice is the superseded one.

  CLAUDE.md §3 corrected.
- **Wed 2 Dec:**
- **Thu 3 Dec:** (mid-sprint check)
- **Fri 4 Dec:**
- **Sat 5 Dec:**
- **Sun 6 Dec:**

## Sprint review

_At sprint close (CLAUDE.md §8): what was shown, which ACs were met, evidence links, and what was carried over and why._

## Retro

- **Keep:**
- **Change:**
- **Try:**
