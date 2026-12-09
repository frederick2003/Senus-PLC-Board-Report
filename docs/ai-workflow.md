# AI-assisted development log

How AI tools were used to build this project: what each was asked, what was kept or changed, and why. The README's "AI-assisted development workflow" section is built from this log (CLAUDE.md §9).

## Tools

| Tool | Used for |
| --- | --- |
| Claude Code (CLI) | Spec drafting, implementation, reviews, sprint housekeeping. Guided by `CLAUDE.md`, `backend/CLAUDE.md` and `frontend/CLAUDE.md`. |

## How we work with it

- **Spec first.** Claude drafts `requirements.md` and stops for review, then writes `design.md` and `tasks.md`. Code is written task by task from `tasks.md` (CLAUDE.md §7).
- **Plan mode for reviews.** Reviews run read-only in plan mode. Fixes only start after the plan is approved.
- **Evidence over claims.** A task is ticked only with the command output that proves it, recorded in `tasks.md`.

## Log

### 15 Nov 2026: Sprint 0 plan and spec 001

- **Asked:** turn the brief into a root `CLAUDE.md`, a Sprint 0 plan and spec 001 (dev environment), with requirements, design and tasks.
- **Kept:** the spec structure (ACs → tasks → tests), parallel backend and frontend tracks, and the gate scripts in `ci/scripts/` that Jenkins will call (no task runner).
- **Changed by the human:** decided to stay on Next.js 15, commit the sub-folder CLAUDE.md files, and use no task runner (requirements "Decisions").

### 15 Nov 2026: T1, T2, T7 implementation

- **Asked:** implement T1 (repo hygiene), T2 (backend scaffold + `/health`) and T7 (frontend scaffold + config) from `tasks.md`.
- **Deviations from the design, with reasons** (recorded in design §3.6, §4.1 and §7):
  - **Backend app factory** (`uvicorn --factory`) instead of a module-level `app`, so importing `app.main` never reads the environment and tests build the app with explicit settings.
  - **AC-8 test asserts on `app.openapi()`**, not on `app.routes`: FastAPI ≥0.163 includes routers lazily, so `APIRoute` objects are no longer exposed there. The published schema is also the contract the frontend generates types from.
  - **Frontend config is parsed lazily** (`getServerConfig()`), so `next build` needs no runtime env. `instrumentation-node.ts` validates config at server start and calls `process.exit(1)`, because Next.js only logs errors thrown from `register()` and keeps serving.
  - **MSW 3** renamed `onUnhandledRequest` to `onUnhandledFrame`; the test setup uses the new name.
  - The current toolchain (Next 15.5, Vitest 5, MSW 3, jsdom 31) needs **Node ≥22.12**, so Node 24 is pinned in `.nvmrc`.

### 20 Nov 2026: review of T1, T2, T7

- **Asked:** review the three merged tasks against spec 001 and suggest next steps.
- **Result:** all claimed ACs met. Eight small findings, fixed in `chore/001-review-fixes` or scheduled into later tasks:
  - `@types/node` bumped from `^20` to `^24` to match the runtime.
  - The `typescript-eslint` `strict` preset added, which design §4.4 called for but the scaffold had dropped. Lint still passes with zero warnings.
  - Design §3.1 updated to the real settings design (`load_settings` vs `get_settings(request)`).
  - `pnpm format:check` added to the planned `frontend-check.sh` (T10).
  - Host-run env loading noted for T14, and the stronger `/health` test noted for T4.
- **Verified rather than assumed:** a reviewer concern that `tsc` would fail on a fresh clone without `next-env.d.ts` was tested and found not to apply.
- **Human decision pending:** the sprint scope cut (move spec 002 and ADR-0003 to ADR-0006 to Sprint 1).

### 20–21 Nov 2026: T3–T14 with parallel agents

- **Asked:** implement the rest of spec 001 task by task, using parallel git worktrees with one Claude Code agent per branch where tasks were independent (T3 with T8, T5 with T9), and one PR into `dev` per task.
- **How agent output was checked:** the agent's report was never the evidence. Before each push, the main session re-ran the gate scripts and the Docker smoke tests itself. Stacked branches were rebased after their base PRs merged, and spec conflicts in design §5 were resolved by hand.
- **Changed after human review:** on PR #12 the reviewer questioned the frontend image's non-root user. Two changes followed:
  - the image now uses a dedicated uid 10001 system user with no login shell, matching the backend, instead of the base image's `node` user;
  - T11 added compose runtime hardening: `no-new-privileges` everywhere, `cap_drop: ALL` on api and web, and only three capabilities for Postgres.
- **Findings the agents surfaced, kept in the docs:**
  - Under corepack, `pnpm --dir frontend` from the repo root runs the wrong pnpm and fails, so the scripts and docs run pnpm from inside `frontend/`.
  - `localhost` can resolve to `::1` on Windows while compose binds IPv4, so URLs use `127.0.0.1`.
  - `typescript` was being traced into the Next standalone image and is now excluded.
- **Flagged, not hidden:** a fully cold build (`--no-cache`) takes about 6 minutes, mostly `pnpm install`, so AC-13's "under 3 minutes on a cold machine" isn't met as worded. This is left for a human decision.
- **Mistake caught:** while testing T13, the main session committed with git hooks bypassed. It then ran the hooks over that commit (all passed) and recorded it here. Commits are not meant to skip hooks.

### 23 Nov 2026: Linear tracking and CodeRabbit (SEN-1)

- **Asked:** set up the Linear team `SEN` the way the founder's other product (Zentry) is set up, and add CodeRabbit as the PR reviewer.
- **Done in Linear through the Linear MCP connector:**
  - a "Senus: agent context (read first)" team document;
  - Projects 001–003, one per spec;
  - a `Sprint 0` milestone;
  - 16 backfilled issues for spec 001 (T1–T15 plus the review-fixes PR), each linked to its PR and with blocker relations copied from `tasks.md`;
  - issues for ADR-0001 to ADR-0006 and chores C-1 and C-2;
  - a new workspace Area label, `ai`.
- **Done in the repo:**
  - `.coderabbit.yaml`, modelled on Zentry's. Its path instructions repeat only the CLAUDE.md rules CI can't check: provenance, no LLM arithmetic, `Decimal` money, no Bedrock in tests, Alembic downgrades, Jenkins credentials and least-privilege IAM.
  - `specs/README.md`.
  - Pointers to both in CLAUDE.md §7 and §9.
- **Human decisions:**
  - Keep this repo's conventions (weekly sprints, spec folders, `feat/NNN-*` branches) rather than adopt Zentry's sprint-less model wholesale. Sprints appear in Linear as `[S<n>]` title prefixes and `Sprint N` milestones, not as cycles.
  - Backfill every 001 task, not only the open ones.
  - CodeRabbit reviews PRs into both `dev` and `main`.

### 23 Nov 2026: Sprint 0 close and end-of-sprint routine (SEN-26)

- **Asked:** after PRs #17 and #18 merged, close the sprint. Keep the sprint files updated whenever a sprint ends, and mirror each one as a Linear document. Add the routine to CLAUDE.md so it happens every time.
- **Done:**
  - `sprints/sprint-0.md` now has final statuses, a review and a retro.
  - `sprints/sprint-1.md` is drafted and marked **Proposed**.
  - Linear has the "Sprint 0" and "Sprint 1" team documents. Project 001 is Completed, and the slipped issues are retitled `[S1]`.
  - CLAUDE.md §8 now has a five-step end-of-sprint routine, and `specs/README.md` points to it.
- **Left for the founder:**
  - The retro was drafted by the agent from the daily log and this file, and is marked for the founder to edit.
  - The Sprint 1 scope is a proposal. It cuts the commitment to the carried-over foundations and moves "Ingestion and parsing" to Sprint 2, following the retro's "commit to less".

### 23 Nov 2026: Sprint 0 retro and Sprint 1 scope confirmed (SEN-27)

- **Asked:** go through the Sprint 0 retro the agent drafted and the proposed Sprint 1 scope with the founder.
- **Human changes to the agent's draft:**
  - Removed "Parallel worktrees" from Keep.
  - Accepted the other 8 retro items as written.
  - Accepted the Sprint 1 scope as proposed (foundations only).
- **Follow-on changes:**
  - The CLAUDE.md §8 roadmap shifted one sprint and gained a Dates column, so submission moves to the week of 4 Jan 2027.
  - The retro's "request Bedrock access now" became a tracked Sprint 1 chore, C-4 (SEN-28). It was renamed from C-3 to avoid a clash with Sprint 0's C-3.

### 24–25 Nov 2026: Spec 002 T3, T5 and T0 in parallel (SEN-32, SEN-33, SEN-29, SEN-41)

- **Asked:** after T2 merged, run T3 (the smee relay and the GitHub App runbook, ending in the founder's browser step) with T5 (reports) and T0 (ADR-0007) alongside it.
- **Agents:** Claude Code ran T3 in the main checkout. Two background sub-agents ran T5 and T0, each in its own git worktree, and committed locally. The founder approved the push and opened the PRs.
- **Kept, with evidence:**
  - The smee relay is built from a pinned image, because no official one exists.
  - The relay's real test caught smee-client 5 stripping the target's trailing slash, which broke delivery to Jenkins. The fix is the `/?` target.
  - The GitHub App was verified by authenticating as the App, not only by the founder looking in the UI.
- **Changed after review (CodeRabbit):**
  - The channel URL is redacted from the relay's logs (#26).
  - ADR-0007: fix branches start from the frozen branch, and a back-port waits while `dev` is frozen (#28).
  - New ADR-0008 for the partial-supersession status, and it keeps every superseder's link (#28).
- **Rejected:**
  - CodeRabbit's lockfile finding on #27. The lockfile was already updated; CodeRabbit's path filter hid it. Shown with `pnpm install --frozen-lockfile`.
- **Human decisions:**
  - ADR-0008 as a separate ADR, rather than relabelling ADR-0002 or folding the status into ADR-0007.
  - The founder accepted ADR-0007 and ADR-0008.
  - The founder asked the agent to merge #26 → #27 → #28. It merged normally: no `--admin` and no bypass.
- **Gotchas:**
  - The founder's runbook step exposed 2 UI gaps: the key is under Credentials → Key pairs, and the download ends in `.pem`.
  - When reviewing, list every review thread with its resolved state. Filtering comments by time missed one #28 comment for a round.

### 25 Nov 2026: Spec 002 T4, the multibranch job (SEN-35)

- **Asked:** plan T4, then implement it after the plan was approved.
- **Agents:** Claude Code alone, in the main checkout. Plan mode came first, and the founder made the one open design choice: how removed jobs are handled.
- **Kept, with evidence:**
  - The job in job-dsl, with exactly three traits and no fork trait.
  - Signature checking through `gitHubPluginConfig`, verified with a forged `curl` delivery (400) and a correctly signed control (200). The secret was read inside the command and never printed.
  - The config is identical across rebuilds, verified by diffing the JCasC export and the job's `config.xml` over two clean `down -v`/`up` cycles.
  - Push to build start in 24 s, and a green `Jenkins` check on PR #30.
- **Changed during implementation:**
  - The planned `gitHubNotificationsSkip()` trait doesn't exist on the pinned plugins. JCasC failed start-up, and the agent read the github-checks plugin's form to find `skipNotifications`.
  - The plan's `queue('senus')` call was removed. Logs showed Jenkins discards the entry at start-up, and a scan happens anyway.
- **Rejected:**
  - An `init.groovy.d` hook that re-applied JCasC after start-up. It was written to fix the job vanishing on first boot. A clean test showed the real cause was a job file copied in from `ref/`, so moving the file fixed it, and the hook did nothing. It was deleted rather than kept as dead code.
- **Human decisions:**
  - Document `down -v` for job changes rather than add a seed job.
  - The founder approved the commit, the push and the PR.
- **Gotchas:**
  - curl needs `-g` for Jenkins `tree=` queries, or the brackets are treated as a glob.
  - The JCasC `viewExport` page needs a POST with a crumb. Use `POST /manage/configuration-as-code/export` instead.

### 25 Nov 2026: Spec 002 T6, the pipeline (SEN-36)

- **Asked:** plan T6, then implement it after the plan was approved.
- **Agents:** Claude Code alone, in the main checkout. Plan mode came first, and the founder chose to merge #30 before branching rather than stack on it.
- **Kept, with evidence:**
  - Three pinned stage images, `build-images.sh`, and the `Jenkinsfile` from design §6.1 without E2E.
  - Jenkins' declarative linter was run against the live controller before the first push, so syntax errors didn't cost a build.
  - The first build was green, with the same test counts as local.
  - Two throwaway PRs proved the red paths (a failing test, a forced timeout). They were closed and their branches deleted afterwards.
- **Changed during implementation:**
  - The build log showed a false `ERROR` from docker-workflow's entrypoint check on `docker:cli`. The fix is `ENTRYPOINT []`, confirmed by the next build.
  - The design's `skipNoSourceCode` option doesn't exist on the pinned Coverage plugin. `enabledForFailure` was added, which AC-15 needs.
- **Planned in, from reading the plugins:** `skipPublishingChecks` on junit and coverage. Without it, each would add its own GitHub check run beside `Jenkins`.
- **Human decisions:** merge #30 first. The plan was approved as written.
- **Slip:** the agent made the two throwaway commits with `--no-verify`. That breaks the hooks rule, although neither commit was merged and CI's lint passed on them. The rule is to run hooks on throwaway commits too.
- **Gotchas:**
  - A stage `timeout` leaves the build `ABORTED` in Jenkins, but the GitHub check reads `failure`.
  - The warm-build time has to be measured on a build that runs alone. With 2 executors, concurrent builds stretch each other (10 min against 4).

### 25–26 Nov 2026: Spec 002 T7, the E2E stage (SEN-37)

- **Asked:** begin T7 once #31 had merged.
- **Agents:** Claude Code alone, in the main checkout.
- **Kept, with evidence:**
  - The spike in design §6.3 was run outside Jenkins first. A container shaped like a stage container attached itself by `$HOSTNAME` and reached `web:3000`.
  - Then the CI mode in `e2e.sh`, the e2e stage image and the E2E stage.
  - The first Jenkins build was green.
  - Lock queueing, a fresh-agent browser install and the database-stop failure path were each shown in real builds.
- **Changed during implementation:**
  - **A separate project name and no host ports in CI.** The agent noticed that `down -v` on the fixed `senus` project would delete a developer's local database on the shared engine, so this was proposed and adopted.
  - **`-f` flags instead of `COMPOSE_FILE`.** The spike failed on Windows, because that variable's separator differs.
  - **`check-yaml` split** to accept Compose's `!reset` tag in one file only.
  - **pnpm `--activate`.** Noticed when `pnpm --version` printed 12.23.0 in a pnpm 10 image.
- **Found by testing, not by review:**
  - An aborted build left the whole stack behind. The design assumed `e2e.sh`'s trap runs on abort, and it doesn't under docker-workflow.
  - Fixed with a teardown from `post { always }`, and re-tested with a second abort.
- **Human decisions:** the founder merged #31 and asked for T7 to begin. The project-name change was the agent's call, recorded as a design deviation for review.
- **Gotchas:**
  - A native Windows PostgreSQL service holds host port 5432, so local `e2e.sh` runs need `DB_PORT=55432`.
  - A push before the PR exists starts a branch build as well as the PR build. That gave a natural two-builds-at-once check.

### 26 Nov – 1 Dec 2026: Spec 002 T8 (audit) and T9 (ruleset) (SEN-34, SEN-38)

- **Asked:** begin T8, then T9 once the founder had made the repo public.
- **Agents:** Claude Code alone, in the main checkout.
- **T8 (audit), kept:**
  - The audit covered everything GitHub would expose. That included the PR refs, which keep closed PRs and deleted branches readable, so they were fetched explicitly. Force-pushes were checked through the activity API.
  - gitleaks ran in Docker at the pre-commit pin. Its one finding was traced to a planted test string and checked against the secret files by count, never printed.
  - The GitHub PR and issue text was scanned too.
  - The author-email exposure was raised as the founder's decision. It was kept out of Linear.
  - The `.claude/` gitignore gap became its own issue (SEN-42), so T8 stayed no-code.
- **T9 (ruleset), kept:**
  - The ruleset file and an idempotent script. It compares before sending, reads back after, and has a `--dry-run`. It uses `gh`'s built-in jq because the Windows host has no `jq`.
  - It was applied only after an explicit founder confirmation.
  - Merge blocking was verified from GitHub's `mergeStateStatus`, not by attempting a merge. As admin, a merge could have bypassed the rule silently and landed a failing test on `dev`.
- **Found:**
  - The check-runs REST endpoint hides superseded runs unless `filter=all` is passed. That is how the T4 orphaned `queued` runs were seen, and shown not to block.
  - `viewerCanMergeAsAdmin` doesn't reflect ruleset bypass.
- **Slip:** a dead first `name=` assignment was left in the script draft and removed before the commit.

### 1 Dec 2026: Sprint 1 close and Sprint 2 proposal (SEN-43)

- **Asked:** close Sprint 1 first (CLAUDE.md §8), at the first session after it ended, before T10.
- **Agents:** Claude Code alone. It flagged that the close was due when T9 started, and ran it once the founder agreed.
- **Kept:**
  - The closed sprint file, with the daily log filled honestly, including "no progress (no session)" for Fri–Sun and the missed mid-sprint check.
  - A review that counts the goal as 1 of 3, and the 1 Dec work (repo public, T9) as Sprint 2, not Sprint 1.
  - A retro drafted and marked for the founder to confirm.
  - 12 issues retitled `[S2]` with moved due dates, and a `Sprint 2` milestone on Project 002. Both Linear sprint documents and the context document synced.
  - Sprint 2 proposed with the carried items first. Corpus and decisions lead, per the retro.
- **Human decisions (founder, same day):**
  - **Confirmed Sprint 2 as proposed.**
  - **Shifted the roadmap one more sprint:** ingestion and parsing moves to Sprint 3, and submission to Sprint 8, the week of 11 Jan 2027. CLAUDE.md §8 is updated.
  - Chose to harden the ruleset on #35 (PRs required, no deletion or force-push, check pinned to the App).
- **Left to the founder:** edit and confirm the draft Sprint 1 retro.

### 1 Dec 2026: C-1 document catalogue (SEN-20)

- **Asked:** begin C-1 after #37 merged.
- **Agents:** Claude Code alone. Throwaway `uv run --no-project --with pypdf` scripts read the documents from the git-ignored `data/` folder; nothing was added to the project.
- **Kept:**
  - `data-catalog.yaml` with every value read from the documents themselves: text layers, magic bytes, PDF structure, and the Information Document for the entity history.
  - Values that couldn't be read (the scans' units and audit opinions) are `null` with a reason, not guessed.
  - A throwaway check showed all 21 files accounted for once, with every hash, size and format matching.
- **Found (each changes how spec 004 must ingest):**
  - 4 PDFs are image-only scans: every page an image, no fonts. They include the FY2026 annual report.
  - 4 `.docx` files are PDFs.
  - The three entity names in CLAUDE.md §3 are one company.
  - The file named `FINAL-APPROVED` is the superseded notice. A rule that trusts file names would pick the stale one.
- **Changed:** CLAUDE.md §3, in the same PR, because the facts it stated were wrong.
- **Slip, caught before committing:** the first draft said ingestion already "refuses" mismatched hashes, and marked the leadership release as having no figures. Both were checked against the text and corrected.

### 3 Dec 2026: Re-plan to the 21 Dec deadline (SEN-45)

- **Asked:** the founder set a deadline (Mon 21 Dec, the earliest date submission could be requested) and asked to re-plan the sprints for a production-quality demo, accepting trade-offs.
- **Agents:** Claude Code alone, in plan mode first: it read the sprint files, specs README, the Linear context document and open issues, then asked the founder four questions before writing the plan.
- **Human decisions (founder):**
  - **Hosting:** one EC2 instance running the compose stack, not ECS Fargate + RDS. Jenkins stays local.
  - **Process:** lean specs (one `spec.md`, one review stop, one issue per task group).
  - **Auth:** app-managed JWT with a seeded CEO account. The founder did **not** accept the other offered cuts (batch-only extraction, Q&A without embeddings, a read-only findings view instead of review), but agreed to deploy a skeleton early and to cut Q&A first if we slip.
  - **LLM provider:** the Anthropic API instead of Bedrock. Claude first proposed a timebox (try Bedrock, switch by Fri 4 Dec). The founder chose to switch outright.
- **Kept:**
  - Roadmap compressed into Sprints 3 and 4, with Mon 21 Dec kept as buffer, a fixed cut order, and the "never cut" list (provenance, validation, golden-tested metrics, live deploy).
  - CLAUDE.md §1, §4, §5, §7, §8, §11 and §12, `specs/README.md`, `.coderabbit.yaml` and `.env.example` updated in one PR. Sprints 3 and 4 proposed.
  - Linear: SEN-28 rescoped to an API key, ADRs SEN-22/23/24 marked with the founder's choices, ADR-0006 moved to Sprint 4, new issues for ADR-0009 (SEN-46) and ADR-0010 (SEN-47), Projects 003 and 004 created.
- **Rejected or changed:** the first draft of the plan kept Bedrock with a fallback. The decision records (ADR-0003/4/5/9/10) are left for their own PR, since an Accepted ADR should be reviewed on its own.

### 3 Dec 2026: ADRs 0003, 0004, 0005, 0009 and 0010 (SEN-22, SEN-23, SEN-24, SEN-46, SEN-47)

- **Asked:** after #39 merged, write the five short ADRs recording the founder's 3 Dec choices.
- **Agents:** Claude Code alone. It loaded the Claude API reference skill before writing ADR-0010, so model IDs, prices, structured-output and PDF limits came from current documentation rather than memory.
- **Kept:**
  - One page per ADR, with each Decision stating the settings later specs need (Terraform and provider versions, region, cookie and token settings, run states, instance size, ECR tags, SSM paths, model IDs).
  - All five are **Proposed**. The founder accepts them, and ADR-0002's status line ("Superseded in part by ADR-0007, ADR-0009") changes in the same PR at acceptance (ADR-0008).
- **Found while writing:**
  - The API's citations can't be combined with structured outputs. So ADR-0010 makes page and snippet schema fields, checked in code against the parsed page text, instead of relying on API citations for provenance.
  - Keeping Jenkins local means ADR-0002's CI bypass exception no longer "ends with spec 003". ADR-0009 says so explicitly.
  - The re-plan's diagram exposed `/api` through Caddy. ADR-0004 and ADR-0009 instead keep FastAPI on the compose network only, so CLAUDE.md §4 was corrected. The instance role also needs ECR pull, which was added to CLAUDE.md §12 and `.coderabbit.yaml`.
  - Next.js has no `/api/health` route, so the deploy smoke test uses the server-rendered system-status page from spec 001.

### 3 Dec 2026: Specs 003 and 004, ADR-0011, and the document reading pass (PR #41)

- **Asked:**
  - draft lean specs 003 and 004;
  - work through CodeRabbit's reviews;
  - then read the source documents to ground the plan: items 1 (scan legibility) and 2 (row labels).
- **Agents:** Claude Code alone.
  - **Scans:** the Read tool couldn't render PDFs (no poppler), so pages were rendered with `pypdfium2` (the library spec 004 uses) into the session scratchpad, then viewed as images.
  - **Text-layer documents:** extracted with `pypdf`.
  - Nothing from `data/` was committed.
- **Kept:**
  - Two CodeRabbit rounds on the specs (16 findings). The 003 restore design was rebuilt around the database's Alembic revision instead of the last deployed SHA, after five findings shared that root cause.
  - ADR-0011 (Proposed) supersedes ADR-0009 in part, as ADR-0001 requires.
  - Fixes in 004: the line item is decided in code from a reviewed label table; full-token value matching; same-document comparisons.
- **Found by reading the documents, and changed in the catalogue and spec 004:**
  - The scans are clean at about 150 dpi.
  - FY2026 and FY2025 are audited, with unmodified opinions, and have mixed consolidated and company statements on known pages.
  - The layout is **FRS 102**, so the line-item list and balance-sheet checks were rebuilt.
  - **FY2024** and **H1 FY2025** comparatives exist, and both were added as periods.
  - **Signs are printed three ways**, including unsigned losses in the H1 release. Sign rules moved into the label table; without them, H1's operating loss would have loaded as a profit.
  - Highlights **truncate** (€836k for 836,991), so the tolerance became one full printed unit.
  - Text-layer rows keep their column order, so a column check is possible where row structure survives.
  - One real discrepancy, H1 highlights' HY25 gross profit "€272.0k" against 272,331, is now an expected finding.
- **Rejected:** keeping the IFRS-style line items and the "total assets = liabilities + equity" check. Neither matches what the documents print.

### 4 Dec 2026: Spec 002 T10 and T11, CI runbook and sign-off (SEN-39, SEN-40, PR #44)

- **Asked:** finish spec 002: the runbook, PR template and README CI section (T10), then the end-to-end sign-off (T11).
- **Agents:** Claude Code alone. T10 was drafted in a separate git worktree (`../senus-t10`), so a load experiment running from the main checkout couldn't be disturbed.
- **Kept:**
  - `docs/runbooks/ci.md`, including lessons from this sprint: don't run `up --build` during a build; list unresolved CodeRabbit threads directly.
  - The PR template with an optional CI bypass section.
  - The README CI section and CLAUDE.md §13 commands.
  - The Verification section, with every AC traced to its task's recorded evidence. Each summarised row was checked against `tasks.md` before committing, which corrected AC-2, AC-3 and AC-7 to the recorded figures.
- **Drills:**
  - **(a) push while Jenkins is down:** passed. The check was posted automatically by branch indexing at start-up.
  - **Cold build:** 18 min 51 s. **Warm build:** 3 min 43 s.
- **Mistakes caught:**
  - The first "cold" build was warm. `docker builder prune -f` keeps cache that existing images use; a true cold build needed `prune -a` plus removing the project's images. The founder approved that.
  - The first redelivery drill was inconclusive. CodeRabbit's PR-description edit sends a `pull_request` event of its own, which built the head before the redelivery arrived. The drill was redone with the relay kept down until CodeRabbit's edits were lost too.
  - Earlier, during planning, Claude claimed the 3 Dec PR-39 incident already proved drill (a). On re-reading the logs it only proved (d), Build Now, because the check came from a manual Build Now.

### 6 Dec 2026: C-4 founder walkthrough and Sprint 2 close (SEN-28)

- **Asked:** whether Sprint 2 was next; then step-by-step instructions for the Anthropic API key, the smoke call and the AWS billing alert; then the sprint close.
- **Agents:** Claude Code alone, using the `claude-api` skill for the key and smoke-call guidance.
- **Kept:**
  - A plain API key, not the `ant` CLI sign-in, because the containers read `ANTHROPIC_API_KEY` from `.env` and EC2 reads it from SSM. The key never entered the chat; the smoke call ran with `$ANTHROPIC_API_KEY` from `.env`.
  - A $50 monthly AWS Budget, created by hand, as the safety net until Terraform lands.
  - The Sprint 2 review and a draft retro; Sprint 3's entry conditions marked as met.
- **Changed along the way:** CloudWatch billing alerts couldn't be enabled on the account. Instead of guessing further, the agent proposed on SEN-48 that spec 003 AC-5 use `aws_budgets_budget` and import the existing Budget. The founder decides.
- **Mistakes caught:** the founder landed on an unfamiliar `settings.aws.com` address. The agent didn't vouch for it, and sent them to type `console.aws.amazon.com` directly before entering root credentials.

### 6 Dec 2026: Spec 003 G1, Terraform foundation (SEN-48)

- **Asked:** write `infra/bootstrap` and `infra/prod` (T1–T3) with the founder's 6 Dec changes: an imported AWS Budget instead of the billing alarm, and lean sizing (`t3.small`, 2 GB swap, 20 GB, ECR keeps 5, USD 25).
- **Agents:** a Claude Code subagent in its own worktree (`.claude/worktrees/sen-48-terraform`). Terraform and tflint ran from pinned Docker images (`hashicorp/terraform:1.10.5`, `tflint:v0.55.1` with the aws ruleset 0.38.0), since neither is installed locally. No AWS credentials were used; no `plan` or `apply`.
- **Kept:**
  - The Budget adopted with an `import` block keyed on the caller's account ID, which `validate` accepts.
  - `GetParametersByPath` needs the path ARN itself, so the SSM allow and the deny's `NotResource` both name `parameter/senus/prod` as well as `parameter/senus/prod/*` (spec §3 updated).
  - The instance ignores AMI changes, so a newer AL2023 image never replaces the host that holds Postgres.
- **Gotcha:** the `aws/ssm` KMS key only exists after the account's first SecureString, so the runbook puts the SSM parameters before the prod `plan`.

### 6 Dec 2026: Spec 004 G1, data model, settings and ingest (SEN-52)

- **Asked:** implement G1 of spec 004 as two stacked PRs: T1 (migration `0002_extraction_model` and ORM models) with T3 (LLM and document-store settings), then T2 (document store, catalogue loader, `ingest` and its CLI).
- **Agents:** a Claude Code subagent in its own git worktree (`feat/004-g1-data-model`), following the `fastapi-readability` skill and backend/CLAUDE.md.
- **Kept:**
  - The migration was autogenerated against a throwaway pgvector container, reviewed and tidied, and `alembic check` reported no drift. A new integration test runs Alembic's `compare_metadata` after `upgrade head`, so a model change without a migration fails CI.
  - Constraint names come from a naming convention on `Base.metadata`, so tests and future migrations can refer to them by name.
  - The CHECK constraints are built from the same `StrEnum`s the code uses, so the Python values and the database can't drift.
- **Changed along the way:** the spec's ERD had `findings.period_id` as plain text; it became a foreign key to `periods`, and the spec was updated in the same PR.
- **Kept (T2):**
  - `ingest` reads and verifies every file (SHA-256, then `%PDF-` magic bytes) before it stores or writes anything, so one mismatch leaves the database and the store untouched. A listed duplicate is checked to be byte-identical, then skipped.
  - Content-addressed storage keys (`documents/<sha256>.pdf`) make re-storing a no-op; the S3 store is tested with botocore's `Stubber`, never real AWS.
  - The real-corpus run used a throwaway pgvector container and a temporary store: 18 registered, 1 duplicate skipped, 0 mismatches; the second run changed nothing.
- **Mistakes caught:** the models declare no ORM relationships, so the unit of work didn't order inserts by foreign key; the constraint tests and `ingest` flush parents first.

### 8 Dec 2026: CodeRabbit findings on PR #48 (SEN-52)

- **Asked:** trigger CodeRabbit on every open PR (all three had been skipped by its free-tier review limit on 6 Dec), then fix the findings on #48.
- **Agents:** Claude Code alone.
- **Kept:**
  - `document_pages` now enforces OCR provenance in the database: a CHECK that the three OCR fields are all set for `vision_ocr` and all null for `text_layer`, and a composite foreign key `(ocr_run_id, document_id)` to `extraction_runs`, the same pattern as `facts` and `findings`. Migration 0002 was edited in place because it hasn't merged.
  - The closed-value columns are typed with their `StrEnum`s through a small `EnumText` type (still `TEXT` in Postgres, so no schema change). Writes pass through unchanged, so the CHECK stays the only place a value is rejected, and the constraint tests still exercise it.
- **Already fixed:** CodeRabbit's 6 Dec finding about settings tests reading the developer's environment was fixed in `cc86c13`.
- **Gotcha:** a `uv run` sync failed with "Access is denied" on the venv's `dist-info`, because OneDrive locks it, and left the editable install half removed. Re-running `uv sync` fixed it.
- **Follow-up:** CodeRabbit pointed out that `Fact.basis` still accepted `Basis.MIXED` in static checks. It became a `Literal` of the two allowed members, with `FACT_BASES` derived from it (`2bfa336`).
