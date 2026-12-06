# Sprint 2: Ship CI, catalogue the corpus, plan ingestion

| | |
| --- | --- |
| **Dates** | Mon 30 Nov – Sun 6 Dec 2026 |
| **Goal** | Spec 002 ships: the `Jenkins` check is required, documented and signed off. The corpus is catalogued, and the decisions that block ingestion are recorded. Spec 004 (ingestion and parsing) is approved, so its tasks can start. |
| **Status** | **Confirmed** 1 Dec 2026 by the founder, as proposed (SEN-43). **Re-scoped 3 Dec** for the 21 Dec deadline (SEN-45, see Re-plan). **Closed Sun 6 Dec 2026**: goal met |
| **Linear** | Team document "Sprint 2: Ship CI, catalogue the corpus, plan ingestion"; issues prefixed `[S2]` |

Sprint 1's retro says to put corpus and decision work **before** a spec's tasks, because the ADRs and chores lost to spec 002 two sprints running. So C-1, ADR-0005 and ADR-0006 lead this sprint. Spec 002 needs only T10 and T11 now; T9 is in review. Spec 004 is committed only as far as an approved spec.

**Sizing.** Sprint 1 finished about 8 spec tasks and 4 ADRs in four working days, and nothing outside its spec. This sprint commits 3 spec tasks, 2 ADRs, 3 small chores, 1 founder step and one spec taken to Approved. That is about the same volume, spread across the work that slipped.

## Re-plan (3 Dec)

**The founder set a deadline: Mon 21 Dec 2026** is the earliest day the project could be asked for, so everything must be submittable by Sun 20 Dec (SEN-45). The old Sprints 3–8 are compressed into Sprints 3 and 4 (CLAUDE.md §8). The goal stays a production-quality demo, so the trade-offs fall on infrastructure ambition and process, not on provenance, validation or tests.

Founder decisions, recorded as short ADRs this sprint:

- **Hosting:** one EC2 instance running the compose stack behind Caddy (TLS), with S3 for documents and backups. No ECS, RDS or ALB. Jenkins stays local; its move to EC2 is post-submission (ADR-0009, superseding ADR-0002 in part).
- **LLM provider:** the Anthropic API, not Bedrock, for extraction, vision OCR, commentary and Q&A (ADR-0010). The embedding model (ADR-0006) is decided when spec 006 starts.
- **Auth:** app-managed JWT with a seeded CEO account (ADR-0004). **IaC:** Terraform (ADR-0003). **Jobs:** in-process runner (ADR-0005).
- **Process:** lean specs, one `spec.md` per feature with one review stop, one Linear issue per task group (CLAUDE.md §7, `specs/README.md`).
- **Order:** a walking skeleton is deployed early in Sprint 3. Q&A is the first thing cut if we slip (cut order in CLAUDE.md §8).

## Committed

Re-scoped 3 Dec. Order for the rest of the week: decisions first, because specs 003 and 004 depend on them.

| ID | Item | Type | Linear | Status |
| --- | --- | --- | --- | --- |
| C-1 | Document catalogue `data-catalog.yaml` for all source files | Chore | SEN-20 | **Done** (PR #38) |
| RP | Re-plan to the 21 Dec deadline: CLAUDE.md, specs README, sprint files, CodeRabbit config, Linear | Chore | SEN-45 | **Done** (PR #39) |
| C-4 | **Changed 3 Dec:** create an Anthropic API key with a monthly spend limit, make a smoke call, and set an AWS billing alarm. Founder step, **by Fri 4 Dec** | Chore | SEN-28 | **Done** 6 Dec (2 days late): key, spend limit, smoke call passed, $50 AWS Budget. CloudWatch billing alerts can't be enabled on this account, so the spec 003 AC-5 change is proposed on SEN-48 |
| ADRs | Short ADRs in one PR: ADR-0003 Terraform (SEN-22), ADR-0004 app-managed JWT (SEN-23), ADR-0005 in-process runner (SEN-24), ADR-0009 EC2 + compose with Jenkins local (SEN-46), ADR-0010 Anthropic API (SEN-47) | ADR | SEN-22, 23, 24, 46, 47 | **Done**: accepted 3 Dec (PR #40) |
| 002 | Jenkins CI: T10 trimmed to the runbook and README CI section (SEN-39), T11 sign-off (SEN-40); then Project 002 Completed | Spec | Project 002 | **Done**: shipped 4 Dec (PR #44), Project 002 Completed |
| 003 | Deploy skeleton: `spec.md` **approved** | Spec | Project 003 | **Approved** 3 Dec (PR #41) |
| 004 | Extraction pipeline (ingestion, parsing and extraction merged): `spec.md` **approved** | Spec | Project 004 | **Approved** 3 Dec (PR #41) |
| B-1 | Flaky `app/error.test.tsx` under host load | Bug | SEN-44 | **Done** (PR #43): cause measured (CPU contention on the shared VM), CI time budgets |
| C-2 | Docs skeletons (`assumptions`, `validation`, `metrics`) | Chore | SEN-21 | **Done** (PR #42) |
| C-5 | Gitignore the local `.claude/` folder | Chore | SEN-42 | **Done** (PR #42) |

**Moved:** ADR-0006 (SEN-25) → Sprint 4 with spec 006, since only Q&A needs embeddings. The old stretch items ADR-0003 and ADR-0004 are now committed; "004 T1" is replaced by the item below.

## Stretch

| ID | Item | Notes |
| --- | --- | --- |
| 003 G1 | Terraform for the EC2 host, once spec 003 is approved and its cost estimate confirmed | A head start on Sprint 3's live URL |

## Roadmap

**Decided 1 Dec (founder):** the roadmap shifted one sprint, with submission in the week of 11 Jan 2027.

**Superseded 3 Dec (founder, SEN-45):** the deadline is now Mon 21 Dec 2026. Sprint 3 (7–13 Dec) gets the skeleton live and the extraction pipeline end to end. Sprint 4 (14–20 Dec) builds the Board Report, the AI layer and the submission material. CLAUDE.md §8 is updated.

## Out of scope this sprint

Pipeline, metrics and auth implementation. AWS resources other than the billing alarm, unless the stretch item is confirmed with a cost estimate.

## Risks

| Risk | Mitigation |
| --- | --- |
| **The `Jenkins` check is now required (T9).** With Jenkins down, nothing merges | Start the stack before merging. The founder-only CI bypass (CLAUDE.md §9, ADR-0007) covers a Jenkins that can't start. T10's runbook documents both |
| An LLM key is needed before extraction starts on Mon 7 Dec (was Bedrock access, open since Sprint 0) | C-4 changed on 3 Dec to an Anthropic API key with a spend limit, due Fri 4 Dec |
| 18 days for work the old plan gave six sprints | Lean specs, a fixed cut order (CLAUDE.md §8), a skeleton deployed early, Mon 21 Dec kept as buffer |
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
- **Wed 2 Dec:** no session logged; C-4 (scheduled today) not done.
- **Thu 3 Dec:** (mid-sprint check) **Re-plan (SEN-45):** the founder set a 21 Dec deadline. The roadmap is compressed to Sprint 4, hosting becomes one EC2 instance, the LLM provider the Anthropic API, specs become lean, and this sprint is re-scoped. Sprints 3 and 4 proposed. PR #39 merged after Jenkins build #2 went green (build #1 was stranded by a controller restart). ADRs 0003, 0004, 0005, 0009 and 0010 drafted as Proposed. ADRs accepted and merged (#40). Specs 003 and 004 drafted (#41), with two CodeRabbit rounds and ADR-0011 proposed. **Document reading pass:** the scans are clean and legible; the accounts are FRS 102 and audited; FY2024 and H1 FY2025 were added as periods; signs are printed three ways; one real highlights-vs-table discrepancy was found. Catalogue and spec 004 updated.
- **Fri 4 Dec:** PR #42 (`.claude/` gitignore, docs skeletons) and PR #43 (SEN-44: a load experiment found CPU contention on the shared Docker VM, plus a second flaky test; CI time budgets fixed) merged. Spec 002 T10 and T11 on PR #44, using the founder's two clicks:
  - **Drills:** (a) push while Jenkins is down, (b) Scan Now, (c) redelivery (redone strictly after CodeRabbit's edit event spoiled the first try) and (d) Build Now all passed.
  - **Timings:** cold 18 min 51 s, warm 3 min 43 s.
  - **AC-16:** red named stage on throwaway PR #45.
  - Every AC verified, and spec 002 marked Shipped.
- **Sat 5 Dec:** no progress (no session).
- **Sun 6 Dec:** C-4 (SEN-28) done with the founder: Anthropic API key (a plain key, since the app reads it from `.env` and SSM), monthly spend limit, smoke call to `claude-sonnet-5-5` passed, and a $50 monthly AWS Budget. CloudWatch billing alerts couldn't be enabled on the account, so a Budget-based AC-5 is proposed on SEN-48. Sprint closed.

## Sprint review

_Closed Sun 6 Dec 2026. Linear: "Sprint 2: Ship CI, catalogue the corpus, plan ingestion" (SEN team document)._

**Goal:** met. Spec 002 shipped with the `Jenkins` check required, the corpus is catalogued, the ingestion decisions are recorded as ADRs, and specs 003 and 004 are approved.

| Committed | Done | Carried to Sprint 3 |
| --- | --- | --- |
| 10 items (re-scoped 3 Dec) | 10 | 0 |

Stretch: 003 G1 (Terraform) not started. It is already committed in Sprint 3 (SEN-48).

**Outcome per item:**
- **C-1** catalogue: PR #38. **RP** re-plan: PR #39. **ADRs** 0003, 0004, 0005, 0009, 0010: PR #40 (ADR-0011 also accepted, PR #41).
- **002** Jenkins CI: T8–T11 done, PRs #35 and #44. Every AC verified, with evidence in `specs/002-jenkins-ci/tasks.md`.
- **003** and **004** specs: approved 3 Dec, PR #41. Task issues SEN-48 to SEN-56 created.
- **B-1** flaky test: PR #43. **C-2** and **C-5**: PR #42.
- **C-4** key and billing: done 6 Dec (SEN-28), 2 days after its due date.

**PRs merged into `dev`:** #35, #37–#44 (9 PRs). #45 was a deliberate red-check PR for AC-16, closed unmerged.

**Scope changes:** the 3 Dec re-plan (SEN-45) re-scoped the sprint for the 21 Dec deadline: C-4 changed from Bedrock access to an Anthropic API key, ADR-0006 moved to Sprint 4, specs 003 and 004 became lean specs, and Sprints 3 and 4 were proposed. B-1 (SEN-44) was added mid-sprint. SEN-57 (orphaned stage containers) was filed for Sprint 3.

## Retro

_Drafted by the agent; **confirmed by the founder** on 6 Dec._

- **Keep:** decisions and chores first. All five ADRs and every chore landed this time, and the mid-sprint check was held and produced the re-plan. Reading the source documents before approving spec 004 caught FRS 102, three sign conventions and truncated highlights.
- **Change:** founder steps still slip. C-4 was open for three sprints and finished two days late; there were no sessions on Mon, Wed or Sat.
- **Try:** do a founder step as a guided walkthrough at the start of a session. C-4 took about 15 minutes that way. In Sprint 3, check vision OCR on the scans on day 1 of 004 G3.
