# Sprint 3: Skeleton live, extraction end to end

| | |
| --- | --- |
| **Dates** | Mon 7 – Sun 13 Dec 2026 |
| **Goal** | The current app is live on an HTTPS URL by **Tue 8 Dec** (spec 003). By **Fri 11 Dec**, all 18 catalogued documents are extracted into Postgres, with full provenance and stored validation findings, and accuracy is reported against the eval set (spec 004). Spec 005 is approved. |
| **Status** | **Confirmed** 6 Dec 2026 by the founder at the Sprint 2 close (proposed 3 Dec at the re-plan, SEN-45). Specs 003 and 004 Approved 3 Dec; task issues SEN-48 to SEN-56 created |
| **Linear** | Team document "Sprint 3: Skeleton live, extraction end to end"; issues prefixed `[S3]` |

The 21 Dec deadline leaves two build sprints (CLAUDE.md §8). This one carries the riskiest work: the deploy, the scanned PDFs, and the accuracy of extraction. It goes first so problems surface with a week to spare.

**Entry conditions (from Sprint 2):**
- specs 003 and 004 Approved;
- ADR-0003, 0004, 0005, 0009 and 0010 Accepted;
- the Anthropic API key working (SEN-28).

**All three were met on Sun 6 Dec** (SEN-28 done at the Sprint 2 close). One open point for 003 G1: CloudWatch billing alerts can't be enabled on the AWS account, so AC-5's alarm is to become an AWS Budget (`aws_budgets_budget`, importing the one made by hand). **Decided by the founder on 6 Dec** (SEN-48); spec 003 is changed in the G1 PR.

If one is missing on Monday, it is the first job.

**Sizing.** About 9 spec-task groups' worth. That is more than any sprint so far, so the order matters and the stretch is real stretch. Use parallel worktrees: the backend pipeline in one, the deploy and infra in another (CLAUDE.md §9).

## Committed

| ID | Item | Type | Linear | Status |
| --- | --- | --- | --- | --- |
| 003 | Deploy skeleton: Terraform (EC2, S3, SSM, role, billing alarm), Caddy TLS, `deploy.sh`, smoke test, nightly `pg_dump`. **Live URL by Tue 8 Dec.** Every apply and deploy is confirmed with a cost estimate | Spec | SEN-48 (G1), SEN-49 (G2), SEN-50 (G3), SEN-51 (G4) | Not started |
| 004 G1 | Data model v1 (documents, periods, facts with provenance, validations, extraction runs), Alembic migration, ERD | Spec | SEN-52 | Not started |
| 004 G2 | `ingest` (hash, S3, register against `data-catalog.yaml`) and `parse` (text layer and page map; Claude vision for the 4 scans; format from the bytes) | Spec | SEN-53 | Not started |
| 004 G3 | `classify` and `extract`: schema-constrained Anthropic API calls into Pydantic models, versioned prompts, token and cost log, in-process runner with CLI and upload trigger | Spec | SEN-54 | Not started |
| 004 G4 | `validate` and `load`: balance sheet, subtotals, cash tie-out, cross-document and precedence checks; findings stored; upsert with provenance | Spec | SEN-55 | Not started |
| 004 G5 | Eval set in `AI/evals/` (hand-checked figures per key document), full run on the corpus (cost estimate first), accuracy in the PR and `docs/validation.md` | Spec | SEN-56 | Not started |
| 005 | Board Report spec (metrics, API, auth, dashboard): `spec.md` **approved** by Sun 13 Dec | Spec | Project 005 (to create) | Not started |

## Stretch

| ID | Item | Notes |
| --- | --- | --- |
| 005 G1 | Metrics module with golden-value tests | Pure functions, so they can start once the data model is fixed |
| 004 deploy | The extracted DB on the live instance | Otherwise it is first thing in Sprint 4 |

## Out of scope this sprint

UI beyond the existing scaffold, auth implementation, commentary and Q&A, embeddings.

## Risks

| Risk | Mitigation |
| --- | --- |
| Vision OCR of the 4 scans (including the FY2026 annual report) is inaccurate | Extract the scans' key statements first and check them against the eval set on day 1 of G3. Cross-document checks against text-layer documents catch errors |
| The deploy takes longer than 2 days | The scope is fixed in spec 003, with no domain and no CD in Jenkins. If Tue slips, the extraction work goes on locally in parallel |
| Extraction cost | Cost estimate before the full run. Sonnet for bulk and Opus only for hard pages. A spend limit on the key |
| Too much for one week | Cut order in CLAUDE.md §8. Within this sprint, the provenance and validation checks are never cut; cross-document checks can narrow to the key pairs (H1 release vs interim accounts, prelim vs annual report) |

## Daily log

- **Mon 7 Dec:**
- **Tue 8 Dec:** (live URL due)
- **Wed 9 Dec:** (mid-sprint check)
- **Thu 10 Dec:**
- **Fri 11 Dec:** (corpus extracted)
- **Sat 12 Dec:**
- **Sun 13 Dec:**

## Sprint review

_At sprint close: outcome per item, evidence links, carried items._

## Retro

- **Keep:**
- **Change:**
- **Try:**
