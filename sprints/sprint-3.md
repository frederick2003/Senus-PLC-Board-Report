# Sprint 3: Re-plan, then the ingestion stage live

| | |
| --- | --- |
| **Dates** | Mon 7 – Sun 13 Dec 2026 |
| **Goal** | **Re-planned 9 Dec (SEN-58)** after the brief changed to an agentic 5-year financial plan, with the interview on Wed 23 Dec and submission on Tue 22 Dec. By Sun 13 Dec: specs 005 and 006 approved; the app live on HTTPS with login and upload (by **Sat 12 Dec**); the corpus extracted with provenance through stage 1 (Ingestion) behind its approval gate; the historicals builder with golden tests |
| **Status** | Confirmed 6 Dec 2026. **Re-planned 9 Dec 2026** (proposed by the agent; the founder approved the re-plan direction the same day) |
| **Linear** | Team document "Sprint 3: Skeleton live, extraction end to end" (to rename); issues prefixed `[S3]` |

**Why it changed.** On 9 Dec the assessor reissued the brief (CLAUDE.md §1). The Board Report dashboard, commentary and Q&A are gone. In their place is a six-stage agentic plan, with a person approving each stage, plus Excel and PowerPoint exports. The founder decided:

- the system is company-agnostic, demoed on Senus;
- AWS EC2 stays;
- spec 004 is trimmed to its essentials (the 004 amendment).

**Progress before the re-plan (7–8 Dec):**

- 004 G1 T1/T3: the data model and settings merged (PR #48).
- T2 (ingest) is in review (PR #49).
- 003 G1: the Terraform foundation is in review (PR #50).

## Committed

| ID | Item | Type | Linear | Status |
| --- | --- | --- | --- | --- |
| Re-plan | CLAUDE.md, the 004 amendment, ADR-0012, sprint files; draft specs 005 and 006 for one review | Chore | SEN-58 | In progress (Wed 9) |
| 005, 006 | Specs **approved** | Spec | Projects to create | Draft (review Thu 10) |
| 003 | Deploy skeleton: Terraform apply (cost confirmed), Caddy TLS, `deploy.sh`, smoke test, nightly `pg_dump`. **Live URL by Sat 12 Dec** | Spec | SEN-48 to SEN-51 | G1 in review (PR #50) |
| 004 G1 | Data model and ingest | Spec | SEN-52 | T1/T3 merged; T2 in review (PR #49) |
| 004 G2 | Parse, `AnthropicLLMClient` and the fake client, vision OCR | Spec | SEN-53 | Not started (Thu 10) |
| 004 G3–G4 | Classify, extract, normalise and provenance checks (trimmed), validate, precedence, load | Spec | SEN-54, SEN-55 | Not started (Fri 11) |
| 004 G5 | Small eval (about 20 figures); the corpus run, cost confirmed | Spec | SEN-56 | Not started (Sat 12) |
| 005 G1–G3 | Auth, organisations and upload; the orchestrator and agent loop; the Ingestion stage and the plan shell UI | Spec | To create on approval | Not started (Fri 11 – Sun 13) |
| 006 G1 | Historicals builder, checks and KPIs, with golden tests | Spec | To create on approval | Not started (Sun 13) |

## Stretch

| ID | Item | Notes |
| --- | --- | --- |
| 006 G2 | Driver catalogue | Pure code; it can start once 006 is approved |

## Out of scope this sprint

The drivers, scenario and report agents; the forecast engine; the exports. All are Sprint 4.

## Risks

| Risk | Mitigation |
| --- | --- |
| The scope roughly doubled with 9 build days left | A fixed timeline in CLAUDE.md §8, with freeze at the end of Fri 18 Dec; the cut order there; the agents write no arithmetic, so the engines stay small and testable |
| Vision OCR of the scans is inaccurate | Extract the FY2026 annual report's statements first; the accounting checks catch errors; the small eval measures them |
| The deploy slips past Sat 12 Dec | The 003 scope is fixed. Local work continues in parallel worktrees (backend agents and engine in one, infra and deploy in another) |
| LLM cost of agent runs while tuning | Recorded fake turns in tests; a cost estimate before each real corpus run; the spend limit on the key |

## Daily log

- **Mon 7 Dec:**
- **Tue 8 Dec:**
- **Wed 9 Dec:** Brief changed to the agentic 5-year plan; re-plan (SEN-58): CLAUDE.md, the 004 amendment, ADR-0012, specs 005 and 006 drafted.
- **Thu 10 Dec:**
- **Fri 11 Dec:**
- **Sat 12 Dec:**
- **Sun 13 Dec:**

## Sprint review

_At sprint close: outcome per item, evidence links, carried items._

## Retro

- **Keep:**
- **Change:**
- **Try:**
