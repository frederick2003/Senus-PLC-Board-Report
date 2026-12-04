# 002: Jenkins CI pipeline: Requirements

| | |
| --- | --- |
| **Status** | **Shipped**, 4 Dec 2026 (every AC verified; see Verification) |
| **Design** | [design.md](design.md) · [tasks.md](tasks.md) |
| **Sprint** | 1 |
| **Depends on** | 001 (shipped), ADR-0002 (accepted) |
| **Unblocks** | 003 (Jenkins moves to EC2), the required `Jenkins` check on every later PR |
| **Linear** | [002 Jenkins CI pipeline](https://linear.app/myzentry/project/002-jenkins-ci-pipeline-10bbd21226ac) |

## Context

Spec 001 created the quality gates as plain scripts: `ci/scripts/backend-check.sh`, `frontend-check.sh` and `e2e.sh`. They run on a laptop or in a Linux container. Nothing runs them automatically yet, so a PR can merge without anyone having run them.

ADR-0002 decided how CI works. This spec turns that decision into something testable:

- Jenkins LTS is configured entirely as code in `ci/jenkins/`.
- The controller runs no builds. One permanent agent runs each stage in a Docker container, using the host's Docker socket.
- Jenkins runs **locally** in Docker this sprint, and GitHub webhooks reach it through a smee.io relay. It moves to EC2 in spec 003.
- Jenkins authenticates as a **GitHub App** and reports each build as a `Jenkins` check run on the PR.
- An hourly scan and documented manual steps recover any missed webhook.
- A repository ruleset requires the check. The founder can bypass it, under the CI bypass rules.

Findings from 001 that this spec must handle:

- **Testcontainers in a container (T6, T15):** an agent running the backend gate inside a container needs `TESTCONTAINERS_HOST_OVERRIDE`.
- **Browsers on a fresh agent (T15):** a fresh Linux agent needs `pnpm test:e2e:install`.
- **Fixed compose project name:** `docker-compose.yml` fixes the project name to `senus`, so two e2e runs at the same time would collide.
- **No reports yet:** only Playwright writes JUnit today. The backend and Vitest write no JUnit or coverage files.
- **Slow first build (001 decision 4):** about 6 minutes, mostly `pnpm install`.

## User stories

- **US-1:** As the **founder**, I want every push and PR checked automatically, with the result shown on the PR, so that broken code can't reach `dev` unnoticed.
- **US-2:** As an **assessor**, I want to rebuild the whole CI setup from the repo with one command and a short runbook, so that I can see it's reproducible and follows Jenkins good practice.
- **US-3:** As a **developer or agent**, I want a red build to tell me which stage failed and why, with test reports, so that I can fix it without re-running everything locally.
- **US-4:** As the **founder**, I want missed webhooks and an offline Jenkins to be recoverable with documented steps, so that CI never silently skips a commit.

## Acceptance criteria

### Controller and agent as code

- **AC-1:** `ci/jenkins/` contains:
  - a `Dockerfile` for the controller, `FROM` an exact `jenkins/jenkins:<lts>-jdk21` tag;
  - `plugins.txt`, where every plugin is pinned to an exact version;
  - `casc.yaml`;
  - an agent `Dockerfile` with the Docker CLI and the compose plugin;
  - `docker-compose.yml` defining the `controller`, `agent` and `smee` services.

  *Verified by:* a file review, and a check script that fails when any plugin line has no `:version`.
- **AC-2:** From a clean machine (no Jenkins volumes), `docker compose -f ci/jenkins/docker-compose.yml up -d --build --wait` starts all three services: the controller and agent **healthy** (their healthchecks), and smee **running and connected** (its log shows `Connected to https://smee.io/…`; it has no healthcheck, so `--wait` only waits for it to run). *(Amended 4 Dec, T11: the original said all three healthy, which smee can't show.)* All of this happens with no setup wizard and no manual step in the UI. The multibranch job for this repo then exists and has scanned its branches. *Verified by:* a manual run, recorded in the sprint log.
- **AC-3:** Rebuilding produces the same Jenkins. After `down -v` and `up` again, the jobs, credentials IDs, security settings and agent are the same, and none of it was configured in the UI. *Verified by:* comparing the JCasC export (`/manage/configuration-as-code/viewExport`) before and after; only the expected differences may appear.
- **AC-4:** The controller has **0 executors**, and every build runs on the permanent agent. Security:
  - anonymous users can't read anything;
  - one admin user is created from a secret;
  - CSRF protection is on;
  - the controller connects to the agent over SSH, inside the compose network, with a key from the secrets folder. Nothing is published to the host (decision 8).

  *Verified by:* a JCasC review, and an anonymous `curl` of `/api/json` returning 401/403.
- **AC-5:** Secrets are kept out of the repo. The GitHub App private key, the webhook secret, the smee channel URL and the admin password are read from a git-ignored `ci/jenkins/secrets/` folder or from environment variables. A committed `ci/jenkins/.env.example` lists them with placeholders, and `casc.yaml` refers to them only by variable. *Verified by:* the gitleaks pre-commit hook passing on `--all-files`, and a review of `casc.yaml`.

### GitHub integration

- **AC-6:** A runbook, `docs/runbooks/jenkins-github-app.md`, lets the founder do the following in the browser:
  - create the GitHub App, with only these repository permissions:
    - Checks: write
    - Contents: read
    - Metadata: read
    - Pull requests: read

    No commit-status permission is needed: builds are reported through the Checks API only (design §5).
  - subscribe it to the push and pull request events;
  - set its webhook to the smee channel URL, with a secret;
  - install it on this repository only;
  - put its key and IDs into `ci/jenkins/secrets/`.

  *Verified by:* the founder following it once, start to finish, with no step missing.
- **AC-7:** A push to any branch, or opening or updating a PR, starts a build within **60 seconds**, delivered through smee. A webhook delivery with a wrong `X-Hub-Signature-256` is rejected and starts no build. *Verified by:* timing a real push, and sending a forged delivery with `curl`.
- **AC-8:** Each build of a PR head reports a check run named **`Jenkins`** on that commit. While running it shows in progress; on success it shows success; on failure it shows failure. It links to the Jenkins build. *Verified by:* viewing a real PR.
- **AC-9:** Missed webhooks are recovered:
  - The multibranch job runs a periodic scan every **1 hour**.
  - With Jenkins stopped, push a commit to a PR, then start Jenkins. That commit gets built and gets its `Jenkins` check without any manual step, at the latest by the next scan.
  - **Scan Multibranch Pipeline Now** builds an unbuilt head straight away.
  - **Build Now** on a PR's branch job re-publishes the check for a head that has already been built.

  *Verified by:* each case run once on the pinned plugin versions, recorded in the sprint log. If the plugins behave differently, the spec and runbook are updated, as ADR-0002 asks.
- **AC-10:** Only branches and PRs from this repository are built. PRs from forks are not built automatically. *Verified by:* the GitHub Branch Source trust setting in `casc.yaml`.

### Pipeline

- **AC-11:** The root `Jenkinsfile` is declarative. Each stage calls one `ci/scripts/*.sh` script, so no gate logic lives in Groovy, and each stage runs in a pinned Docker image (`agent { docker { image … } }`). *Verified by:* review. Every command a stage runs can also be run locally from the README.
- **AC-12:** The backend gate (`backend-check.sh`) and the frontend gate (`frontend-check.sh`) run as **parallel** stages. The backend stage sets `TESTCONTAINERS_HOST_OVERRIDE`. Both report the same test counts as a local run, including the integration tests (no skips). *Verified by:* comparing the build log with a local run at the same commit.
- **AC-13:** After the gates pass, an **Images** stage builds the `runtime` targets of the `api` and `web` images. A build failure fails the pipeline. *Verified by:* the build log.
- **AC-14:** An **E2E** stage runs `e2e.sh` against the compose stack and always tears it down, even if the build fails or is aborted. Two builds running at the same time don't collide. Each branch runs one build at a time, and a newer push aborts the older build. E2E stages from different builds queue behind one lock, `e2e-stack`, so only one compose stack runs at a time. A fresh agent installs Playwright's browsers itself. *Verified by:* two PR builds triggered together, both green; `docker ps -a` and `docker volume ls` show nothing left behind.
- **AC-15:** Every test stage publishes the reports its test runner produced, including when the stage fails. Any test run that **completes**, with or without failures, always produces and publishes them:
  - **JUnit XML:** pytest and Vitest in the gate stages, Playwright in E2E, published with the JUnit plugin;
  - **coverage:** pytest (`coverage.xml`) and Vitest (Cobertura or LCOV), published with the Coverage plugin.

  Some stages produce no report files, and their missing reports don't fail the publish step:
  - a stage skipped because an earlier stage failed (for example, E2E after a red gate);
  - a stage that fails before its runner writes anything (for example, a timeout or setup error before pytest, Vitest or Playwright starts).

  Such a stage is still shown as failed or skipped. A test failure makes the build and the `Jenkins` check fail. Coverage is **reported, not enforced**, in this spec.

  *Verified by:*
  - a green build page showing all three JUnit results and both coverage reports;
  - a deliberately failing backend test, which turns the check red, publishes the backend JUnit report with that failure, and skips E2E without a report error;
  - a gate stage forced to fail before pytest starts (the timeout check in AC-16), which shows the stage as failed and causes no report-publishing error.
- **AC-16:** A failure is easy to diagnose. Each part is checked on its own:
  - **Failing stage in the check summary.** *Verified by:* a throwaway PR with a lint **or type** error shows a red `Jenkins` check whose summary names the failing stage; fixing the error turns it green. *(Amended 4 Dec, T11: the pre-commit hook rejects ESLint errors at commit time, and hooks are never skipped, so a lint error can't be pushed honestly. A type error passes the hook and fails the Frontend gate's `tsc` step, which exercises the same named-stage path.)*
  - **Stage timeouts.** Every stage has a timeout. *Verified by:*
    - reviewing the `Jenkinsfile`: each stage has a `timeout` inside `steps`, so time spent waiting for an executor or for the `e2e-stack` lock doesn't count against it, and the pipeline also has one overall that bounds the waiting (design §6.1);
    - temporarily lowering one stage's timeout below its run time on a throwaway branch: the build fails with a timeout message that names that stage.
  - **Timestamps.** Every console log line starts with a timestamp. *Verified by:* reading any build's console log.
  - **Workspace cleanup.** The workspace is cleaned after each build, pass or fail. *Verified by:* listing the agent's workspace directory for that job after a build; it is empty.
  - **E2E artefacts on failure.** When Playwright has run, a failed E2E stage keeps the Playwright HTML report and traces as build artefacts. If the stage fails before Playwright starts (for example, the compose stack never becomes healthy), the compose status and logs printed by `e2e.sh` are the diagnostics, and no report is expected. *Verified by:* the AC-14 failure path (the database stopped mid-run, as in 001 T12) produces a build whose artefacts include `playwright-report/` and at least one trace file.

### Merge gate

- **AC-17:** A repository **ruleset** on `dev` and `main` requires the `Jenkins` check. Its only bypass actor is the **Repository admin** role, in *pull requests only* mode. *Verified by:* `gh api repos/…/rulesets` showing the rule, and a PR with a red check that can't be merged without the bypass. Rulesets need a public repository on the free plan (the API returns 403 on a private one), so the repository is **made public within this spec** (decision 1). Before that, a **pre-publication audit** must pass: gitleaks over the full git history, and no source document (PDF/DOCX) or brief file ever committed. Its report goes on the task issue. Until the ruleset is applied, this AC stays open. GitHub doesn't block merges without a green `Jenkins` check, but the rules themselves still apply: the green-check and CI bypass rules in CLAUDE.md §9 and ADR-0002 must be followed by hand.
- **AC-18:** The **CI bypass** procedure from ADR-0002 is written down for daily use in `docs/runbooks/ci.md`:
  - when a bypass is allowed;
  - that all three gates must pass locally at the PR head SHA;
  - the **CI bypass** section the PR must contain;
  - the target-branch freeze, as ADR-0002 states it and ADR-0007 amends it;
  - the recovery path for a red post-bypass build, as defined by ADR-0007 (decision 5).

  A `.github/pull_request_template.md` has sections for the spec and ACs, and an optional CI bypass section. *Verified by:* review.

### Documentation

- **AC-19:**
  - The README gets a **CI** section covering: starting and stopping Jenkins, its URL, the GitHub App runbook, how to read a failed check, and the recovery steps (scan, redelivery, Build Now).
  - CLAUDE.md §13 lists the Jenkins commands.
  - `docs/ai-workflow.md` logs notable AI usage for this spec.

  *Verified by:* following the README section on a clean checkout.
- **AC-20:** The full pipeline (both gates, Images and E2E) runs green on a real PR into `dev`. The PR records the build duration, both warm and cold. The target for a warm build (Docker layer cache present) is **under 15 minutes**. The cold time is recorded, not enforced. *Verified by:* the PR and build links in `requirements.md` §Verification.

## Non-functional requirements

- **NFR-1:** No secrets in the repo. The pre-commit hooks, gitleaks included, pass on `--all-files`.
- **NFR-2:** Everything is pinned: the Jenkins LTS tag, plugin versions, the agent base image and every stage image tag. Updates are deliberate PRs.
- **NFR-3:** The same `ci/jenkins/` files run on the Windows dev machine (Docker Desktop) and on a Linux host, so spec 003 can move to EC2 without a redesign. Only host-specific values (the webhook URL, how secrets are delivered) differ, through environment variables.
- **NFR-4:** No AWS resources and no paid services. smee.io is free.

## Out of scope

- Jenkins on EC2, its IAM role, HTTPS ingress and Secrets Manager delivery (spec 003).
- CD: pushing to ECR, deploying to ECS, running migrations as an ECS task, smoke tests on the live URL (the deploy sprint). The `Jenkinsfile` only needs to leave room for these stages on `main`.
- Building fork PRs, and notifications (email or Slack).
- Coverage thresholds as a gate (they may come later, per spec).
- A registry cache or prebuilt dependency image for cold builds (spec 003, with ECR). This spec relies on the host's Docker layer cache.

## Decisions (resolved 23 Nov 2026)

1. **The repo goes public within this spec,** before the ruleset task, so AC-17 closes this sprint at no cost. The founder changes the visibility after the pre-publication audit (AC-17) passes.
2. **E2E runs on every PR,** not only on `dev` and `main`.
3. **One required `Jenkins` check.** Its summary names the failing stage (AC-8, AC-16).
4. **`main` runs the full pipeline,** the same CI as `dev`, before any CD stages exist.
5. **ADR-0007 is written in this sprint** (SEN-29), before the runbook task. It supersedes ADR-0002's freeze clause with this rule: the fix PR may merge with a green `Jenkins` check, never by bypass, and the freeze lifts when Jenkins builds the resulting head green.
6. **Concurrency (AC-14):** the agent has 2 executors, so the two gates run in parallel within a build. Each branch allows one build at a time (`disableConcurrentBuilds(abortPrevious: true)`), and E2E stages share the `e2e-stack` lock.
7. **No commit-status permission (AC-6).** The design reports builds through the Checks API only and turns off the branch source's commit statuses, so the GitHub App needs one permission fewer than first drafted.
8. **SSH agent, not WebSocket (AC-4).** An inbound agent's secret derives from the controller's identity key, which changes on every clean rebuild. An SSH agent uses a key pair from `ci/jenkins/secrets/`, so a rebuild reconnects without a handshake, as AC-3 requires (design §3).

## Verification

Evidence for every AC. "tasks.md T*n*" points to that task's *Check* notes, which record the commands, build numbers and results. PR numbers are this repository's.

| AC | Evidence | Met |
| --- | --- | --- |
| AC-1 | T1 and T2 (PRs #24, #25): file review; `ci/scripts/check-plugin-pins.sh` fails on an unpinned plugin line (tasks.md T1) | ✅ |
| AC-2 | **Clean machine:** T4 (PR #30), `up -d --build --wait` with no volumes, controller and agent healthy in 114–123 s on 3 clean starts, and the `senus` job's first scan ran with no manual step (tasks.md T4). **smee running and connected** (as amended): the 4 Dec clean-checkout run below logged `Connected to https://smee.io/…` and `Forwarding … to http://controller:8080/github-webhook/`. No setup wizard in either | ✅ |
| AC-3 | T4: across two further `down -v`/`up` cycles, the 260-line JCasC export differed only in the 3 encrypted secret values (a new instance key each time); credential IDs, security and the node were identical, and `job/senus/config.xml` was byte-identical (tasks.md T4) | ✅ |
| AC-4 | T1 and T2: 0 executors in `casc.yaml`; anonymous `/api/json` and `/computer/api/json` return 403, and a POST without a crumb returns 403; SSH agent on the compose network, no published ports (tasks.md T1, T2) | ✅ |
| AC-5 | T3 (PR #26): secrets read from the git-ignored `ci/jenkins/secrets/` or `.env`; gitleaks clean (tasks.md T3); confirmed again by the T8 audit | ✅ |
| AC-6 | T3: the GitHub App runbook followed once by the founder, start to finish (tasks.md T3) | ✅ |
| AC-7 | T4: a push started its build **24 s** after it finished, relayed by smee. Deliveries with a wrong or missing `X-Hub-Signature-256` got **400** and started nothing; a correctly signed ping got 200 (tasks.md T4) | ✅ |
| AC-8 | T4 and T6: the `Jenkins` check runs on every PR (in progress, success and failure, with a link to the build), e.g. PRs #31–#43 | ✅ |
| AC-9 | Hourly scan configured (`periodicFolderTrigger('1h')`, T4). Recovery cases, on this PR (#44): (a) push while Jenkins is down, then start it: Jenkins stopped 11:43:31, `f84985b` pushed 11:43:40 (no `Jenkins` check), Jenkins started 11:44:54 without a rebuild, check posted automatically 11:45:00, build PR-44 #2 caused by `BranchIndexingCause`, green, 4 Dec; (b) Scan Now: after the hourly scan at 12:37:07, `b411812` was pushed with the relay down (12:37:58) and the relay kept down past CodeRabbit's edits (12:41:08). The head had no `Jenkins` check and no event arrived. The founder clicked Scan Multibranch Pipeline Now at 12:43:19 ("Started by user Admin"). The scan logged "Changes detected: PR-44 (f4a3002 → b411812)" and "Scheduled build for branch: PR-44", and build PR-44 #5 started with `BranchIndexingCause`, check posted 12:43:26, 4 Dec; (c) redelivery: with the relay stopped, `f4a3002` was pushed at 12:18:41 and the relay kept down until CodeRabbit's PR edits were also lost (12:22:33), so the head had no `Jenkins` check. The founder redelivered the `synchronize` event from the GitHub App's *Recent deliveries*; the relay forwarded exactly one POST (12:26:19), and build PR-44 #4 started, with the cause "Pull request #44 updated", 4 Dec. (A first attempt at 12:05 was inconclusive: a CodeRabbit `pull_request` edit event built the head before the redelivery arrived.); (d) Build Now re-publishes a check for an already-built head: PR-39 #1 (stranded by a restart) → #2 posted the check, 3 Dec | ✅ |
| AC-10 | T4: `casc.yaml` and the job DSL trust only this repository's branches and PRs, not forks (tasks.md T4) | ✅ |
| AC-11 | T6 (PR #31): declarative `Jenkinsfile`; each stage calls one `ci/scripts/*.sh` in a pinned image (tasks.md T6) | ✅ |
| AC-12 | T6: Backend and Frontend run in parallel; test counts match a local run at the same commit (tasks.md T6) | ✅ |
| AC-13 | T6: the Images stage builds both `runtime` targets (tasks.md T6) | ✅ |
| AC-14 | T7 (PR #34): two PR builds at once both green; the `e2e-stack` lock; nothing left in `docker ps -a` or `docker volume ls`; aborted and failed builds tear down (tasks.md T7) | ✅ |
| AC-15 | T5 and T6 (PRs #27, #31): three JUnit and two coverage reports published; a failing backend test (throwaway PR #32) publishes its report and skips E2E without a report error; a forced timeout (throwaway PR #33) publishes nothing and errors nothing (tasks.md T6) | ✅ |
| AC-16 | **Failing stage named, then fixed** (as amended, lint **or type** error), on throwaway draft PR #46 (closed), 4 Dec: a deliberate type error (`b27610f`) gave a red check titled `Gates/Frontend: error in 'sh' step`, whose summary names `Gates / Frontend / Frontend / Shell Script`; the fix (`17c65e0`) turned the check green (`success`, 13:52:18). Throwaway PR #45 showed the same red step earlier, with Images and E2E skipped. **Timeouts:** the forced timeout on throwaway PR #33 names its stage, and every stage has a `timeout` inside `steps` (T6). **Timestamps:** on every console line. **Workspaces:** empty after builds (T6). **E2E artefacts:** kept on failure (T7, PR-34 #2) | ✅ |
| AC-17 | T8 (SEN-34): pre-publication audit clean, repo made public on 1 Dec. T9 (PR #35): ruleset applied; a red check is `BLOCKED`; bypass is admin-only, for PRs only (tasks.md T9) | ✅ |
| AC-18 | T0 (PR #28) ADR-0007; T10 (this PR): `docs/runbooks/ci.md` §5 and `.github/pull_request_template.md`'s CI bypass section | ✅ |
| AC-19 | T10 (this PR): README CI section, CLAUDE.md §13 Jenkins commands, `docs/ai-workflow.md` entry. **Clean-checkout run, 4 Dec:** a fresh `git clone` of this branch at `3eed710` (0 tracked changes, no secrets, no `.env`); step 1's secrets copied in, as created by `jenkins-github-app.md`; step 2's `up -d --build --wait` exited 0 in 157 s, with images rebuilt from an empty build cache; controller and agent healthy, smee connected, anonymous `/api/json` 403, the `senus` job present with 20 branch and PR jobs, last scan `SUCCESS`, no setup wizard. It reused Jenkins' volumes, so it proves a clean checkout, not a clean machine (that's AC-2) | ✅ |
| AC-20 | The full pipeline green on this PR (#44). **Cold:** PR-44 #2 = **18 min 51 s**, after deleting all build cache (`docker builder prune -a`) and the project's stage and app images. Gates ~4.5 min, Images ~6.6 min (`senus-web` cold `next build` 5 min 11 s), E2E ~7 min. **Warm:** PR-44 #1 = **3 min 43 s**, against the 15-minute target. Both green, 4 Dec | ✅ |
| NFR-1 | `pre-commit run --all-files` at `ca30b02` (this PR, 4 Dec): every hook passed on every file (gitleaks, ruff check and format, ESLint and Prettier, YAML, end-of-file, large files, merge conflicts), exit 0, nothing modified; the source-document guard had no files to check, as none is tracked. T8's full-history gitleaks scan was also clean | ✅ |
| NFR-2 | Jenkins LTS tag, plugins, agent and stage images all pinned (T1, T2, T6, T7) | ✅ |
| NFR-3 | The same `ci/jenkins/` files on Windows Docker Desktop. A Linux host is checked when Jenkins moves to EC2, which ADR-0009 defers until after submission | ✅ (Windows); Linux deferred |
| NFR-4 | No AWS resources and no paid services (smee.io is free) | ✅ |
