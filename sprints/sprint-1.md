# Sprint 1: Decisions, CI and the corpus

| | |
| --- | --- |
| **Dates** | Mon 23 Nov – Sun 29 Nov 2026 |
| **Goal** | Every decision that blocks ingestion is recorded, Jenkins checks every PR, and the source corpus is catalogued so ingestion can start against a fixed set of files. |
| **Status** | **Confirmed** 23 Nov 2026 (SEN-27). Drafted at the Sprint 0 close (SEN-26) |
| **Linear** | Team document "Sprint 1: Decisions, CI and the corpus"; issues prefixed `[S1]` |

The roadmap in CLAUDE.md §8 had Sprint 1 as "Ingestion and parsing". Sprint 0 carried over nine items, and its retro says to commit to less. So this sprint finishes the foundations, and the ingestion spec only gets its requirements drafted. Ingestion and parsing is Sprint 2, and the rest of the roadmap has shifted by one sprint (CLAUDE.md §8), which puts submission in the week of 4 Jan 2027.

## Committed

| ID | Item | Type | Linear | Status |
| --- | --- | --- | --- | --- |
| ADR-0001 | Record architecture decisions (adopt ADRs) | ADR | SEN-18 | **Done** (PR #21) |
| ADR-0002 | CI/CD on Jenkins | ADR | SEN-19 | **Done** (PR #22) |
| ADR-0007 | Recovery from a red post-bypass build (002 T0) | ADR | SEN-29 | **Done** (PR #28) |
| ADR-0008 | Allow an ADR to be superseded in part. Added from review | ADR | SEN-41 | **Done** (PR #28) |
| ADR-0005 | Background jobs: SQS + worker vs in-process | ADR | SEN-24 | Not started |
| ADR-0006 | Embedding model and vector store | ADR | SEN-25 | Not started |
| C-1 | Document catalogue `data-catalog.yaml` | Chore | SEN-20 | Not started |
| C-2 | Docs skeletons (`assumptions`, `validation`, `metrics`) | Chore | SEN-21 | In progress (`ai-workflow.md` done) |
| C-4 | Request Bedrock model access (Claude + embeddings) and set an AWS billing alarm. Founder step, from the Sprint 0 retro | Chore | SEN-28 | Not started |
| 002 | Jenkins CI pipeline: requirements → design → tasks → implement | Spec | Project 002 (milestone `Sprint 1`) | T0–T6 merged (PRs #24–#28, #30, #31) (7/12). T7 (SEN-37) in review (PR #34) |

## Stretch

| ID | Item | Notes |
| --- | --- | --- |
| ADR-0003 | IaC tool: Terraform vs CDK (SEN-22) | Blocks spec 003 (AWS foundation) |
| ADR-0004 | Auth: Cognito vs app-managed JWT (SEN-23) | Needed by the Board Report UI sprint |
| 004 | Ingestion and parsing: draft `requirements.md` only | Next free spec number; Linear Project created as Backlog |

## Out of scope this sprint

Extraction, metrics, auth implementation, any AWS resources or deploys, except the billing alarm in C-4.

## Risks

| Risk | Mitigation |
| --- | --- |
| Bedrock model access is still not requested (carried from Sprint 0) | Request Claude and embedding model access this week |
| Jenkins on a local Windows host can't receive GitHub webhooks | Use a local Jenkins in Docker, triggered by polling or by hand, until spec 003 moves it to EC2 |
| Jenkins agents run the backend gate inside a container | Set `TESTCONTAINERS_HOST_OVERRIDE` (found in 001 T15), and run `pnpm test:e2e:install` on fresh agents |

## Daily log

- **Mon 23 Nov:** Sprint 0 closed (SEN-26). This file drafted from the carried-over items. Scope confirmed by the founder as proposed; C-4 (Bedrock access) added from the retro; the Sprint 0 retro finalised (SEN-27).
- **Mon 23 Nov (later):** ADR-0001 written (SEN-18): `docs/adr/` with README index and template; CLAUDE.md §4 and `.coderabbit.yaml` point to it.
- **Mon 23 Nov (later):** ADR-0001 accepted and merged (PR #21). ADR-0002 drafted (SEN-19) after the founder chose: local first then EC2, host Docker socket, smee.io relay, and a GitHub App.
- **Mon 23 Nov (later):** ADR-0002 accepted and merged (PR #22) after three CodeRabbit rounds. Spec 002 `requirements.md` drafted (20 ACs, 4 open questions); it stops for review before the design.
- **Mon 23 Nov (later):** Spec 002 requirements approved, with the founder's answers to all open questions:
  - the repo goes public within the spec;
  - E2E on every PR, one `Jenkins` check, full CI on `main`;
  - ADR-0007 written this sprint;
  - 2 executors plus an E2E lock.

  `design.md` and `tasks.md` drafted (12 tasks, T0–T11). **Capacity risk:** that is about Sprint 0's whole throughput, so it gets a mid-sprint check on Thu 26 Nov.
- **Mon 23 Nov (later):** Spec 002 approved (PR #23) and the Linear issues created (T0 = SEN-29, T1–T11 = SEN-30 to SEN-40). T1 (SEN-30) is implemented: the controller is on Jenkins 2.580.2 LTS with 92 pinned plugins, JCasC security, 0 executors, and comes up from a clean start in 36 s. A narrow `.gitleaks.toml` handles plugin-pin false positives. The first allowlist attempt hid real secrets and was caught by a planted-token test.
- **Mon 23 Nov (later):** T1 merged (PR #24). Its review changed: the gitleaks allowlist (tightened), the plugin reset on start, and `init-secrets.sh` (umask and Linux ownership). GitGuardian flagged a plugin pin, a false positive. **The pre-commit hooks had not been installed in this clone**; they are now. T2 (SEN-31) is implemented: SSH agent with Docker. The smoke build **proved the `--volumes-from` workspace sharing** that design §11 flagged as the top risk. Two JCasC gotchas were found and recorded in design §4.
- **Tue 24 Nov:** T2 merged (PR #25) after two more CodeRabbit rounds. T3 (SEN-32) implemented, with T5 (SEN-33) and T0 (SEN-29) in parallel worktrees. T3 adds the webhook secret, a pinned smee relay image and the GitHub App runbook. The relay test found that smee-client 5 strips the target's trailing slash, which broke delivery to Jenkins; worked around and recorded in design §3. T3 waits on the founder creating the App.
- **Wed 25 Nov:** The founder created and installed the GitHub App by following the runbook. It was checked by authenticating as the App: 4 permissions, 2 events and 1 repo. The runbook gained 2 fixes (the key is under Credentials → Key pairs, and the file ends in `.pem`).
  - CodeRabbit reviews:
    - #26: the smee channel URL was logged, so it is now redacted.
    - #27: a false positive (CodeRabbit skips lockfiles).
    - #28: 4 findings. Fix branches now start from the frozen branch. The back-port to a frozen `dev` waits. The "Superseded in part" status needed **ADR-0008** (SEN-41), and it keeps links to every superseder.
  - The founder accepted ADR-0007 and ADR-0008.
  - Merged in order: T3 (PR #26), T5 (PR #27), T0 with ADR-0008 (PR #28).
  - Spec 002 is at 5/12, with T4 (SEN-35) next. Ahead of the Thu 26 Nov capacity check.
- **Wed 25 Nov (later):** T4 (SEN-35) implemented and PR #30 opened.
  - Jenkins now has the multibranch job. It connects as the GitHub App, verifies webhook signatures, and posts one `Jenkins` check run.
  - Every T4 check passed: clean `up` with a scanned job; identical config across rebuilds; no fork trait; forged deliveries rejected with 400; push to build start in 24 s; a green `Jenkins` check on the PR.
  - Gotchas recorded in design §4 and §5:
    - a job file under `ref/` hid the job on first boot;
    - `queue()` is lost at start-up;
    - each build leaves an extra `queued` check run, which T9 must account for.
  - The founder chose to document `down -v` for job changes rather than add a seed job.
- **Wed 25 Nov (later):** T4 merged (PR #30). T6 (SEN-36) implemented and PR #31 opened.
  - The real `Jenkinsfile`: Prepare, then the Backend and Frontend gates in parallel, then Images, each in a pinned stage image.
  - Green on the first build. 37 + 14 tests, the same as local, with the testcontainers integration tests running from a stage container. Two coverage reports, and still a single `Jenkins` check.
  - Throwaway PRs proved the red paths. A failing test turns the check red with its report published. A forced timeout before pytest names the stage, with no publish error.
  - Warm build 4 min 9 s.
  - Gotchas recorded in design §6.1 and §6.2: `docker:cli`'s entrypoint raced docker-workflow's check, and stage containers run as uid 1000 with no `HOME`.
- **Wed 25 Nov (late):** T6 merged (PR #31). T7 (SEN-37) implemented and PR #34 opened.
  - The E2E stage runs Playwright from a stage container attached to the stack's network. The spike in design §6.3 worked first time, so no fallback was needed.
  - CI now uses its own compose project (`senus-e2e`) with no host ports, so it can't wipe a local `senus` stack on the shared Docker engine.
  - Verified:
    - two builds queued on the `e2e-stack` lock, with the wait outside the timeout;
    - a fresh agent downloads Chromium itself;
    - stopping the database gives a red check with the report and a trace archived.
  - **Found:** an aborted build skipped `e2e.sh`'s trap and left the stack behind. A `post` teardown now removes it, checked with a second abort.
  - Warm full pipeline: 2 min 23 s.
- **Thu 26 Nov:**
- **Fri 27 Nov:**
- **Sat 28 Nov:**
- **Sun 29 Nov:**

## Sprint review

_At sprint close (CLAUDE.md §8): what was shown, which ACs were met, evidence links, and what was carried over and why._

## Retro

- **Keep:**
- **Change:**
- **Try:**
