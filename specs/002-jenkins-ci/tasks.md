# 002: Jenkins CI pipeline: Tasks

Each task is one PR into `dev`, on a branch named `feat/002-<task-slug>`. Each task has a Linear issue, `[S1] 002 T<n>`, in Project 002 with milestone `Sprint 1`, and the PR title carries its `SEN-N` ID. Tick a task only when its listed checks pass, and write the evidence under it, as in spec 001.

**Order and parallel tracks:**
- T1 → T2 → T3 → T4 → T6 → T7 → T11 are sequential.
- **T5** can run alongside T1–T4, in a separate worktree.
- **T0** (ADR-0007, SEN-29) can run alongside T1–T7, and must merge before T10.
- **T8** can run any time. The founder makes the repo public after T8, and before T9.
- **T9** needs T4, T5, T6 and T7. The `Jenkins` check must run every gate and the E2E stage before it can be required. Otherwise a check that only runs the placeholder `Jenkinsfile` would let PRs merge unchecked.

**Founder steps:**
- T3: create and install the GitHub App.
- T8: make the repo public.
- T9: confirm before the ruleset is applied.

## Track 0: decision

- [x] **T0: ADR-0007, recovery from a red post-bypass build** (SEN-29).
  - Write `docs/adr/0007-…md`: the fix PR may merge with a green `Jenkins` check, never by bypass, and the freeze lifts when the resulting head builds green.
  - Change ADR-0002's status line to "Superseded in part by ADR-0007". Nothing else in ADR-0002 changes.
  - Update the ADR index and CLAUDE.md §9.

  _ACs: AC-18 (enables)._ _Check:_ CodeRabbit is clean; ADR-0002's diff touches only its status line.

  _Evidence (24 Nov):_
  - `docs/adr/0007-recovery-from-a-red-post-bypass-build.md`, accepted by the founder on 25 Nov 2026, together with ADR-0008. It also records the edge cases: only fix PRs merge while frozen (a revert counts), a red head repeats the loop, Jenkins going down again keeps the freeze, and the founder records the recovery in the CI bypass section.
  - `git diff origin/dev -- docs/adr/0002-ci-cd-on-jenkins.md` → one line changed, the status row.
  - Index, CLAUDE.md §9 and AC-18's freeze bullet updated. `.coderabbit.yaml` doesn't repeat the bypass rule, so it is unchanged.
  - **CodeRabbit (PR #28), two findings, both fixed:**
    1. **A fix branch is cut from the frozen branch, not from `dev`.** Otherwise a fix for a red `main` would also release whatever has landed on `dev` since. When `main` was frozen, the fix is then brought back into `dev` by a normal PR. ADR-0007 decision 1 and CLAUDE.md §9 are updated.
    2. **"Superseded in part by" wasn't an allowed status under ADR-0001.** The founder chose a separate ADR: **ADR-0008 (SEN-41)** adds the status, and ADR-0001's status line becomes "Superseded in part by ADR-0008". `git diff origin/dev -- docs/adr/0001-*.md` shows one line changed, the status row.
    3. **(Second review) Several partial superseders.** ADR-0008 now says the status line keeps a link to every superseding ADR, oldest first, including after a later ADR replaces the rest. Before, a second partial superseder would have replaced the first in the status line.
    4. **(Second review) Back-port when both branches are frozen.** ADR-0007 assumed `dev` is never frozen when a `main` fix is brought back. Now the back-port follows `dev`'s state: the usual rules if `dev` isn't frozen; otherwise it waits for `dev`'s freeze to lift, unless it also qualifies as a fix for `dev`'s red build.

## Track A: Jenkins as code

- [x] **T1: Controller image, pinned plugins, security.** (SEN-30)
  - `ci/jenkins/controller/Dockerfile` on a pinned LTS JDK 21 tag.
  - `plugins.txt` resolved once and fully pinned.
  - `ci/scripts/check-plugin-pins.sh`.
  - `casc.yaml` covering security (admin from a secret, no anonymous read, CSRF) and `numExecutors: 0`.
  - `ci/jenkins/docker-compose.yml` with the `controller` service and a healthcheck.

  _ACs: AC-1 (part), AC-4 (part)._ _Check:_
  - `up -d --build --wait` comes up healthy with no setup wizard;
  - anonymous `curl /api/json` → 401/403;
  - `check-plugin-pins.sh` passes, and fails on an unpinned line in a scratch copy.

  _Evidence (23 Nov), Windows + Docker Desktop 28.4:_
  - **Image and plugins.** `jenkins/jenkins:2.580.2-lts-jdk21` is the current `lts-jdk21`, the same image ID (`sha256:74401de6…`). The 16 top-level plugins resolve to **92** pinned plugins (`plugins.txt`). `check-plugin-pins.sh` → `all 92 plugins pinned`. A scratch copy with `git`, `foo:latest` and `bar:experimental` added fails on exactly those 3 lines, exit 1.
  - **Startup.** `docker compose -f ci/jenkins/docker-compose.yml up -d --build --wait` → `Healthy`, and the log shows "Jenkins is fully up and running". No `secrets/initialAdminPassword` is created, so there is no setup wizard. After `down -v` (no volumes left) and `up` again → healthy in **36 s**.
  - **Security (AC-4):**
    - anonymous `/api/json` and `/computer/api/json` → **403**;
    - wrong password → 401;
    - `admin` with the secret → 200;
    - `useSecurity: true`;
    - the built-in node has `numExecutors: 0`, mode `EXCLUSIVE`;
    - crumb issuer `DefaultCrumbIssuer`, and a POST without a crumb → 403.
  - **Gates.** The pre-commit hooks pass on the changed files, and gitleaks passes on `--all-files`.
  - **Deviations:**
    - `init-secrets.sh` lands in T1 (admin password only). T2 adds the SSH key pair.
    - JCasC rejected `crumbIssuer.standard.excludeClientIPFromCrumb`, because the option was removed in this LTS, so `crumbIssuer: "standard"` is used. This is good evidence that JCasC fails loudly on configuration it doesn't recognise.
    - **New `.gitleaks.toml`** (design §2): gitleaks' `generic-api-key` rule flagged 31 plugin pins (`*-api:<version>`) as keys. The allowlist applies only to that rule, and only when the whole finding is exactly a `name:version` pin.
      - A first attempt (path + regex, `condition = "AND"`) behaved like a path-only allowlist on v8.30 and **hid a real GitHub token** planted in `plugins.txt`, so it was dropped.
      - Final check: the real `plugins.txt` → no leaks. Planted `ghp_…` and `xoxb-…` tokens in `plugins.txt` → caught (`github-pat`, `slack-bot-token`). A generic `client_secret` → caught, the same with and without the config.
      - **Tightened after CodeRabbit review:** the `name:<digit>…` pattern also matched a generic secret like `token:` followed by a 32-character hex string. The allowlist now only matches the Jenkins plugin version shape, `<name>:<digits/dots/dashes>.v<hex/_>`. Re-checked: the real `plugins.txt` → no leaks. That `token:` line → caught, both in another file and inside `plugins.txt`, alongside `ghp_…` and `xoxb-…` (3 of 3).
  - **CodeRabbit follow-ups:**
    - **Pinned plugins on every start.** `jenkins_home` persists `plugins/`, and the image only copies a reference plugin when it is newer, so a persisted newer or removed plugin could outlive its pin. A new `controller/entrypoint.sh` clears `plugins/` before handing over to the image's own `tini` + `jenkins.sh`. Check: plant `zz-stale-plugin.jpi` in the volume and restart → the log shows "resetting …"; the file is gone; the controller is healthy; and `/pluginManager/api/json` shows **92 installed = 92 pinned, 0 version mismatches, 0 unpinned**. The compose comment on the volume is corrected.
    - **`init-secrets.sh`.** It sets `umask 077` before creating anything, so the file is never briefly 0644 (CWE-377). On native Linux it hands secret files to uid 1000, the Jenkins container user, and keeps them 0600, since bind-mounted secrets keep host ownership. Checked in `debian:trixie-slim` as root with `umask 022`: `admin-password` is `600` owned `1000:1000`, `secrets/` is `700`, and a re-run leaves the file unchanged. A non-root Linux user is asked for `sudo`. Docker Desktop needs neither step.
- [x] **T2: SSH agent with Docker.** (SEN-31)
  - `ci/jenkins/agent/Dockerfile`, `jenkins/ssh-agent` with the Docker CLI and compose plugin, pinned.
  - `entrypoint.sh` adds `jenkins` to the socket's group and writes `docker-gid`.
  - The `agent_work` named volume.
  - `init-secrets.sh` creates the admin password and the agent SSH key pair.
  - The JCasC SSH node `docker-agent` with 2 executors.
  - A temporary smoke pipeline job that runs `docker version` inside an `agent { docker }` stage container and writes a file to the workspace.

  _ACs: AC-1, AC-4._ _Check:_
  - the agent is online after `up`;
  - the smoke build passes and runs `on docker-agent`;
  - the file is visible from the agent (proves `--volumes-from`, design §11);
  - the smoke job is removed before merge.

  _Evidence (23 Nov), Windows + Docker Desktop 28.4:_
  - **Images.** `jenkins/ssh-agent:9.8.0-jdk21` is the same image as today's `latest-jdk21` (Debian trixie, Java 21, `jenkins` uid 1000). It adds `docker-ce-cli 5:28.4.0` (matching the host engine), `docker-buildx-plugin 0.39.1` and `docker-compose-plugin 5.8.0`, all pinned.
  - **Keys.** `init-secrets.sh` adds an ed25519 key pair with the same rules as the admin password (`umask 077`, never overwritten, given to uid 1000 on Linux). The private key is the JCasC credential `agent-ssh`. The public key reaches the agent as a Docker secret, and the entrypoint exports it for `setup-sshd`.
  - **Start-up.** `up -d --build --wait` brings both services up healthy. `/computer/docker-agent/api/json` shows `offline: false` and `numExecutors: 2`. The launch log says `Launcher: SSHLauncher … Agent successfully connected and online`. The entrypoint logs `jenkins added to group root (gid 0)`: on Docker Desktop the socket's group is 0, so the existing `root` group is reused (design §3).
  - **Smoke build (`t2-smoke` #3: SUCCESS).**
    - A first stage on `docker-agent` read `docker-gid` = `0`.
    - The `agent { docker { image 'docker:28.4.0-cli' … } }` stage logged `docker-agent seems to be running inside container bfbb2767…`. It ran `docker run … -u 1000:1000 --group-add 0 --volumes-from bfbb2767…`, inside a stage container (`4ffb8862…`) with `uid=1000 groups=0(root),1000`. `docker version` → `server 28.4.0`, and it wrote `smoke.txt`.
    - A later stage running directly on the agent read the same path: `written-in-stage-container`.

    **This proves design §11's `--volumes-from` assumption, so no fallback is needed.** It also proves a value read in one stage can feed a later stage's `args` (design §6.1).
  - **Rebuild.** After `down -v` (no `senus-ci` volumes left) and `up` again: healthy in 51 s, the agent online **3 s** later with no manual step, and `docker-gid` recreated. Anonymous access is still 403. `check-plugin-pins.sh` still reports 92 pinned.
  - **The smoke job is removed** from `casc.yaml`. After `down -v`/`up`, `/api/json` lists no jobs.
  - **Gotchas, recorded in design §4:**
    1. JCasC substitutes **every** `${…}` in `casc.yaml`, including those in inline job-dsl pipeline scripts. Builds #1–#2 failed with an empty `--group-add` until the variables were escaped as `^${…}`. The real `Jenkinsfile` is read from the repo, so it isn't affected.
    2. job-dsl **does not delete** a job that is removed from `casc.yaml`. It stayed in `jenkins_home` until `down -v`. T4 must handle this for AC-3's rebuild check.
  - **CodeRabbit follow-up: recovering a half-made key pair.** `ssh-keygen` writes the private key first, so an interrupted run could leave no `.pub`. The script then skipped generation, and compose couldn't supply the agent's secret. Now a missing `.pub` is rebuilt from the private key (`ssh-keygen -y`, with `sudo` if a non-root Linux user can't read the uid-1000 file). Checked: a complete pair is left unchanged; on Windows, deleting the `.pub` rebuilds the same key; on Linux as root, the rebuilt key matches, both files are `600 1000:1000`, and the agent reconnects with the rebuilt key after `--force-recreate`.
  - **Second CodeRabbit follow-up: the rebuild is atomic.** It now writes to a `mktemp` file in `secrets/` and moves it into place only if `ssh-keygen -y` succeeds and the output is non-empty. An empty `.pub` counts as missing. Checked: an empty `.pub` is rebuilt to the same key. On Linux as a non-root user with `sudo` unavailable, the rebuild fails with exit 1 and "re-run to retry", leaving **no `.pub` and no temp file**. A retry as root then rebuilds it (`600 1000:1000`).
- [x] **T3: Secrets, smee and the GitHub App runbook.** (SEN-32)
  - `ci/jenkins/secrets/` git-ignored (with a README), and `ci/jenkins/.env.example`.
  - The `smee` service, pinned.
  - `docs/runbooks/jenkins-github-app.md`, covering:
    - the four App permissions (decision 7);
    - the push and pull request events;
    - the smee URL and webhook secret;
    - installing on this repo only;
    - the PKCS#8 key conversion.
  - **Founder step:** follow the runbook and create and install the App.

  _ACs: AC-5, AC-6._ _Check:_
  - gitleaks `--all-files` passes;
  - the founder completes the runbook with no missing step (recorded);
  - the App shows as installed on this repo only.

  _Evidence (24 Nov), Windows + Docker Desktop 28.4:_
  - **Secrets.** `init-secrets.sh` now also creates `webhook-secret`: 64 hex characters, written to a `mktemp` file and moved into place only when complete, and never overwritten. Two runs in a row: the second leaves all four files unchanged. On Linux as root with `umask 022`: `600 1000:1000`, 64 bytes, no temp file left. The App's private key is the only file added by hand. `ci/jenkins/.env.example` lists `SMEE_URL` and `GITHUB_APP_ID`. `.env` and `secrets/*` were already git-ignored in T1.
  - **smee image.** There is no maintained official image (`ghcr.io/probot/smee-client` doesn't exist), so `ci/jenkins/smee/` builds one: `node:22.23.5-alpine` pinned by digest, and `smee-client` 5.0.0 (the current `latest`) locked by `package-lock.json` and installed with `npm ci`. It runs as `node` (uid 1000) and publishes no ports.
  - **Without `SMEE_URL`:** `up -d --build --wait` brings all three services up. smee logs that the relay is idle and points to the runbook, so Jenkins still works before the App exists.
  - **Relay test on a throwaway channel** (`SMEE_URL` passed through the environment, not `.env`): a POST with `X-GitHub-Event: ping` to the channel → smee `POST http://controller:8080/github-webhook/ - 200`, and the controller logged `PING webhook received`. Signature checking arrives in T4.
  - **Deviation, recorded in design §3.** The first relay test failed with `Method POST required`. smee-client 5 strips the trailing `/` from `--target`, and Jenkins redirects `/github-webhook` to `/github-webhook/`, which turns the POST into a GET. The target is now `…/github-webhook/?`: the empty query keeps the slash.
  - **The channel URL is never logged (CodeRabbit, PR #26).** The stock client prints the full URL on connect, and ADR-0002 treats it as a secret. `relay.mjs` starts the client with a logger that replaces any `https://smee.io/…` with `https://smee.io/<redacted>`, in errors too. Checked on the real channel: `Connected` and `Forwarding` are redacted, a test delivery still posts `- 200`, and the channel ID appears 0 times in `logs smee`.
  - **Scope.** The App credential, the webhook-secret credential and `gitHubPluginConfig` stay in T4, so `up` works before the App exists.
  - **Founder step done (AC-6).** The founder followed the runbook start to finish: App `senus-ci-frederick2003` created, key converted (`openssl pkey` → `key OK`, PKCS#8 header), download deleted, App installed, the pings delivered, and `.env` and `secrets/` ignored (`git status` shows nothing untracked).
  - **Checked as the App.** A JWT signed with `github-app-key.pem` for `GITHUB_APP_ID` authenticated to `GET /app`, which proves the key matches the App:
    - permissions are exactly `checks: write`, `contents: read`, `metadata: read` and `pull_requests: read`;
    - events are `push` and `pull_request`;
    - there is one installation (user `frederick2003`, `repository_selection: selected`), whose installation token lists exactly 1 repo, `frederick2003/Senus-PLC-Board-Report`. The token was revoked afterwards.
  - **Relay with the real channel:** smee `Connected`, and two `POST http://controller:8080/github-webhook/ - 200` for the App's pings.
  - **Runbook gaps found by the founder, both corrected:**
    1. The private key is on the App's **Credentials** page under **Key pairs**, not under **Private keys** on **General**.
    2. The download ends in `.private-key.pem`. Typing the name without `.pem` fails, so step 5 now says so.
- [x] **T4: Multibranch job and GitHub integration.** (SEN-35)
  - `jobs/senus.groovy` via job-dsl: App credentials, branch and PR (head) discovery, no forks, `gitHubStatusChecks` named `Jenkins` with `skipNotifications(true)` (no commit statuses), `periodicFolderTrigger 1h`.
  - The webhook secret in `gitHubPluginConfig`.
  - A placeholder `Jenkinsfile` that only echoes, replaced in T6.

  _ACs: AC-2, AC-3, AC-7, AC-8, AC-10._ _Check:_
  - clean `up`: the job exists and has scanned;
  - JCasC export diff before and after `down -v`/`up`;
  - push to build start ≤ 60 s;
  - a forged `curl` delivery is rejected;
  - a PR shows the `Jenkins` check;
  - the job config has no fork trait.

  _Evidence (25 Nov), Windows + Docker Desktop 28.4, PR #30:_
  - **Clean `up` (AC-2).**
    - `down -v` left 0 `senus-ci` volumes. `up -d --build --wait` brought the controller and agent up healthy in 114–123 s, and smee started; it has no healthcheck.
    - `/api/json` lists one job, `senus`. Its first scan ran with no manual step: it connected as the App (`GitHub App senus-ci`), processed 19 branches, and finished `SUCCESS`.
    - Anonymous `/api/json` gets 403, and `docker-agent` is online.
    - Repeated on 3 clean starts.
  - **Rebuild (AC-3).** Two further clean `down -v`/`up` cycles (B and C).
    - The JCasC export (`POST /manage/configuration-as-code/export`, 260 lines) differs in exactly 3 lines: the encrypted values of the 3 secret credentials. That is expected, because `down -v` regenerates the instance key that encrypts them.
    - The credential IDs (`agent-ssh`, `github-app`, `github-webhook-secret`), `hookSecretConfigs`, the location URL, security and the node are identical.
    - The export doesn't include jobs, so `job/senus/config.xml` was compared too: byte-identical.
  - **No fork trait (AC-10).** The traits in `config.xml` are exactly `BranchDiscoveryTrait`, `OriginPullRequestDiscoveryTrait` and `GitHubSCMSourceStatusChecksTrait`. "fork" appears 0 times.
  - **Forged delivery (AC-7).** These were `curl` POSTs to `/github-webhook/` with a push payload for this repo:
    - with a wrong `X-Hub-Signature-256` → **400**;
    - with no signature → **400**.

    After both, the queue was empty, the job had no SCM event (no `events.log`), and the scan log was unchanged. As a control, a ping signed with the real secret → **200**.
  - **Push to build (AC-7).**
    - Pushing `feat/002-multibranch` started branch build #1 **24 s** after the push finished. Its cause was "Push event to branch feat/002-multibranch", relayed by smee.
    - Opening PR #30 started `PR-30` #1 ("Pull request #30 opened").
    - Both runs of the placeholder `Jenkinsfile` passed, on `docker-agent`.
  - **Check run (AC-8).**
    - The PR head `8cb5239` has a `Jenkins` check run from `senus-ci-frederick2003`: started 17:47:56, completed 17:48:02, `success`. It links to `http://127.0.0.1:8080/job/senus/job/PR-30/1/display/redirect`.
    - `gh pr checks 30` shows `Jenkins pass`. No commit status is posted.
  - **Deviations, recorded in design §4 and §5:**
    1. **`gitHubNotificationsSkip()` doesn't exist** on the pinned plugins. That trait comes from a plugin we don't install. JCasC failed start-up loudly with `MissingMethodException`. The github-checks trait's `skipNotifications(true)` does the same job.
    2. **A job file under `ref/` hid the job on its first boot.** `jenkins.sh` had copied `ref/jobs/senus.groovy` into `jenkins_home/jobs/`. Because that folder existed, Jenkins listed it before JCasC ran, then dropped the job JCasC created. The job was on disk but missing until a restart. The job files now live at `/usr/share/jenkins/casc-jobs/`. An empty `jenkins_home` has no `jobs/` folder, so nothing is dropped; that was checked on 3 clean starts. Adding a job to an existing `jenkins_home` would hit the same drop, so the founder's `down -v` rule covers adding a job as well as removing or renaming one.
    3. **`queue('senus')` was dropped.** JCasC runs before Jenkins loads its queue, so the entry is discarded ("Loading queue will discard previously scheduled items"). It isn't needed: job-dsl creating the job (a clean `up`) or updating it (a restart) starts a scan on its own. Both were seen.
    4. **Each build leaves an extra `queued` check run.** checks-api publishes "queued" before the build exists, and github-checks then creates a new run when the build starts. So each commit has one run stuck at `queued`, beside the real one that goes in progress, then success. GitHub's latest-run view and `gh pr checks` both use the real one. **T9 confirmed the ruleset does too:** #35's head had an orphaned `queued` run and was `CLEAN`. No setting turns it off: `skipProgressUpdates` still sends the queued status.
  - **Review follow-ups (`/code-review`, CodeRabbit on #30):**
    - **The App ID check moved from compose into the controller's entrypoint.** A required compose variable (`${GITHUB_APP_ID:?}`) also broke `down`, `down -v` and `logs`, because Compose checks variables when it loads the project. Checked with the ID blanked in the shell: `ps` works, and `up` fails with the runbook message. A clean `down -v`/`up` with the real `.env` (cycle D) was then healthy, with `config.xml` identical to cycle C and the export again differing only in the 3 encrypted secrets.
    - **The orphaned `queued` run can't block a merge yet.** No ruleset or branch protection exists while the repo is private: `gh api …/rulesets` and `…/branches/dev/protection` both return 403. **Resolved in T9:** it doesn't block under the ruleset either (see T9's evidence).
    - **Accepted risk, recorded in design §4:** any `Jenkinsfile` can use the GLOBAL `github-app` credential, which discovery requires. Only people with push access can run one (AC-10).
    - The runbook is reordered so the stack starts after the App exists (step 7, with a ping redelivery). Runbook §8 now holds the `down -v` rule for job changes until `ci.md` (T10).

## Track B: reports (parallel with Track A)

- [x] **T5: Test and coverage reports from the gates.** (SEN-33)
  - Add `pytest-cov`. `backend-check.sh` writes `backend/test-results/{junit,coverage}.xml`.
  - Add `@vitest/coverage-v8`. The Vitest config writes `frontend/test-results/junit.xml` and `frontend/coverage/cobertura-coverage.xml`.
  - `.gitignore` updated.

  _ACs: AC-15 (part)._ _Check:_
  - both gate scripts still pass locally, with the same test counts (37 and 14);
  - the four report files exist and parse;
  - `git status` is clean after a run.

  _Evidence (24 Nov), Windows + Docker Desktop 28.4:_
  - **Versions.** `pytest-cov 7.1.0` (pulls `coverage 7.17.5`) in the backend dev group. `@vitest/coverage-v8 5.1.0`, the same version as `vitest`: pnpm first resolved 5.1.1, whose peer dependency is exactly `vitest 5.1.1`, so it was pinned back to match.
  - **Backend.** `backend-check.sh`'s test step is the design §7 command. All steps pass: **37 passed**, coverage 98% (224 statements).
  - **Frontend.** `vitest.config.mts` adds the `junit` reporter and v8 coverage (`text` + `cobertura`). The `test` script is now `vitest run --coverage`, so `pnpm test` and the gate both write the reports; `test:watch` stays coverage-free. All steps pass: **14 passed**, coverage 97.9% of lines. Coverage only counts files the tests load (Vitest's default with no `coverage.include`).
  - **Reports.** All four parse with `xml.etree`: `backend/test-results/junit.xml` (`tests=37 failures=0`), `backend/test-results/coverage.xml` (`line-rate=0.9821`), `frontend/test-results/junit.xml` (`tests=14 failures=0`), `frontend/coverage/cobertura-coverage.xml` (`line-rate=0.9787`). The Vitest file sits beside Playwright's `test-results/junit/e2e.xml` and `test-results/artifacts/`, so neither overwrites the other.
  - **Git.** `.gitignore` adds `backend/test-results/` explicitly; the existing unanchored `test-results/` and `coverage/` patterns already cover both frontend folders. `git status` after both runs shows only the intended edits. Pre-commit hooks pass on the changed files.

## Track C: pipeline

- [x] **T6: Stage images and the Jenkinsfile (gates and images).** (SEN-36)
  - `ci/images/{backend,frontend,docker}/Dockerfile`, pinned.
  - `ci/scripts/build-images.sh`.
  - `Jenkinsfile` per design §6.1, without E2E: options, parallel gates with `TESTCONTAINERS_HOST_OVERRIDE` and `--add-host`, Images stage, report publishing, execution timeouts inside `steps` plus the 60-minute pipeline timeout (design §6.1), no `skipDefaultCheckout()`, and `post { cleanup { cleanWs() } }` on each stage that has an `agent` (Backend, Frontend and Images). Do not add cleanup to the `Gates` parent stage, which has no agent or workspace.

  _ACs: AC-11, AC-12, AC-13, AC-15, AC-16 (part)._ _Check:_
  - a green PR build with gate test counts equal to local;
  - JUnit and coverage published;
  - a failing-test PR is red with its report published;
  - a forced pre-pytest timeout fails cleanly with no publish error;
  - timestamps in the log;
  - every stage's workspace on the `agent_work` volume is empty after the build.

  _Evidence (25 Nov), Windows + Docker Desktop 28.4, PR #31:_
  - **Images (NFR-2).**
    - `ci/images/backend` is `python:3.12.16-slim-trixie` plus uv from `ghcr.io/astral-sh/uv:0.13.7`.
    - `ci/images/frontend` is `node:24.22.3-trixie-slim`, with pnpm 10.10.0 prepared at build time.
    - `ci/images/docker` is `docker:28.4.0-cli`.
    - All tags are the same as spec 001's and the host engine's.
  - **Local baseline at the same commit.** `backend-check.sh`: **37 passed**. `frontend-check.sh`: **14 passed**. `sh ci/scripts/build-images.sh` built `senus-api:ci` and `senus-web:ci`. Jenkins' declarative linter (`/pipeline-model-converter/validate`) accepted the `Jenkinsfile`.
  - **Green builds (AC-11, AC-12, AC-13).**
    - The branch build `feat/002-pipeline` #1 and the PR builds `PR-31` #1 and #2 are `SUCCESS`, every stage `Running on docker-agent`.
    - The gates run in parallel (workspaces `senus_PR-31` and `senus_PR-31@2`, with interleaved timestamps).
    - pytest ran **37 passed**, including the testcontainers integration tests, with no skips: `TESTCONTAINERS_HOST_OVERRIDE` and `--add-host` work from a stage container. Vitest ran **14 passed**.
    - Images built both `runtime` targets.
    - Every console line has a timestamp.
  - **Reports (AC-15).**
    - JUnit on the build: 51 tests (37 + 14), 0 failed, 0 skipped.
    - Coverage `backend-coverage`: 98.21% of lines, as T5's local run. Coverage `frontend-coverage`: 97.87%.
    - The commit has one check run from the App, `Jenkins` (`success`). There is no `Tests` or coverage run, because `skipPublishingChecks` works.
  - **Failing test (throwaway PR #32, closed).** A deliberately failing backend test:
    - pytest `1 failed, 37 passed`, and the build is `FAILURE`;
    - JUnit records 1 failed of 52, and both coverage reports are still published;
    - `Images` is skipped;
    - the `Jenkins` check is `failure`, titled `Gates/Backend: …`, and its summary names the step `Gates / Backend / Backend / Shell Script` (AC-16, failing stage).
  - **Forced timeout (throwaway PR #33, closed).** The Backend timeout was set to 20 s, and it fired during mypy, before pytest started.
    - The log shows `Cancelling nested steps due to timeout`, then `Timeout has been exceeded`. Jenkins records the build as `ABORTED`. That is what the `timeout` step does.
    - The `Jenkins` check concludes **`failure`**, titled `Gates/Backend: error in 'sh' step`, with the summary `Timeout has been exceeded`. So the stage is named (AC-16).
    - junit and recordCoverage logged "no files found" and **didn't fail or change the result** (AC-15).
  - **Workspaces (AC-16).** After every build, each `senus_PR-3x`, `@2` and `@tmp` directory under `/home/jenkins/agent/workspace` holds 0 entries. `docker ps -a` shows no stage, testcontainers or Ryuk containers left, and no anonymous volume dates from these builds.
  - **Durations (for AC-20, not enforced here).**
    - Branch build #1, the first run with empty dependency caches: **4 min 43 s**.
    - `PR-31` #2, warm and building alone: **4 min 9 s**. The gates took 2 min 45 s (pytest about 1 min, the longest step) and Images 38 s.
    - The uv cache is 181 MB and the pnpm store 754 MB.
    - `PR-31` #1 took 10 min, because it ran alongside the two throwaway builds on the agent's 2 executors.
  - **Deviations, recorded in design §6.1 and §6.2:**
    1. **`docker:cli`'s entrypoint raced docker-workflow's `cat` check** and logged a false `ERROR: The container started but didn't run the expected command`. The stage still ran fine. The Images image sets `ENTRYPOINT []`, and the warm build has no `ERROR` line.
    2. **Stage containers run as uid 1000 with no passwd entry.** The images set `HOME=/tmp`, and the frontend image prepares pnpm into a world-readable `COREPACK_HOME`.
    3. **`build-images.sh` is POSIX `sh`,** because `docker:cli` (Alpine) has no bash.
    4. **The design's `skipNoSourceCode` doesn't exist on the pinned Coverage plugin.** `sourceCodeRetention: 'NEVER'` is used instead, plus `enabledForFailure: true`, without which a failed stage's coverage is skipped.
    5. **`cleanWs(deleteDirs: true, disableDeferredWipeout: true)`,** so the workspace is empty when the build ends, not later in the background.
    6. **Dependency caches on `agent_work`** (`UV_CACHE_DIR`, `npm_config_store_dir`), set in the `Jenkinsfile`. Pruning them goes into `ci.md` (T10).
  - **`/code-review` follow-ups (7 nits, no bugs):**
    - **Fixed:**
      - A missing `docker-gid` now reaches Prepare's explanatory error.
      - uv keeps its hardlink mode, because the cache and the venv share `agent_work`.
      - Design §6.1 uses `dockerArgs`.
      - The script no longer points to a runbook that doesn't exist yet.
    - **Documented in comments:**
      - Every `docker` agent must share the host's socket group.
      - `:ci` tags are last-writer-wins and never run.
      - `abortPrevious` must be revisited on `main` when CD stages arrive. AC-14 asks for it on every branch today.
    - **Left as is:** the frontend image's `PNPM_VERSION` duplicates `packageManager`. A mismatch fails loudly at the first pnpm call, and reading the version from the repo would need the whole repo as the build context.
    - **Check build (`PR-31` #4): `SUCCESS` in 2 min 34 s,** 37 and 14 tests, and the workspaces are empty. Build #3 ended `NOT_BUILT`, because #4's push aborted it: `abortPrevious` behaved as AC-14 describes.
  - **Process slip.** The two throwaway commits were made with `--no-verify`. The test file passes ruff in place, and CI's lint step passed on it before pytest ran. Neither commit was merged.
- [x] **T7: E2E stage.** (SEN-37)
  - **Spike** design §6.3 first: network-attach from a stage container on Docker Desktop.
  - `ci/images/e2e/Dockerfile`.
  - The `e2e.sh` CI mode (`E2E_NETWORK_ATTACH=true`, container ID from `$HOSTNAME` inside the stage container).
  - An E2E stage with `lock('e2e-stack')` in `options`, a 15-minute timeout inside `steps`, JUnit, artefacts on failure, and `post { cleanup { cleanWs() } }`.

  _ACs: AC-14, AC-16 (part)._ _Check:_
  - the spike result is recorded (or the fallback chosen and design §6.3 updated), including that the ID `e2e.sh` attaches matches the running stage container (`docker ps`);
  - two PR builds triggered together are both green, the second's E2E waited on the lock, and its wait didn't count towards its 15-minute E2E timeout;
  - stopping the database mid-run produces artefacts with `playwright-report/` and a trace;
  - nothing is left in `docker ps -a` / `docker volume ls`;
  - a local `bash ci/scripts/e2e.sh` still passes.

  _Evidence (25–26 Nov), Windows + Docker Desktop 28.4, PR #34:_
  - **Spike (design §6.3): network attach works, so no fallback.** A `docker:28.4.0-cli` container, started the way docker-workflow starts stage containers (`-u 1000:1000`, the socket mounted, `--group-add 0`), did the following:
    - its `$HOSTNAME` (`b350276e9d8b`) matched its own ID in `docker ps --no-trunc`;
    - it attached itself to `senus-e2e_default`;
    - it fetched `http://web:3000` (`<title>Senus PLC Board Report</title>`) and `http://api:8000/health` (`{"status":"ok"}`);
    - it detached.

    In Jenkins, every E2E stage logged the ID it attached (for example `35bce5c7487c`), and Playwright passed on `http://web:3000`.
  - **Image.** `ci/images/e2e` is `node:24.22.3-trixie-slim` with pnpm 10.10.0, `docker-ce-cli 5:28.4.0`, buildx 0.39.1, compose 5.8.0, and Playwright 1.65.1's Chromium system libraries. As uid 1000: Docker 28.4.0, Compose v5.8.0, bash 5.2.
  - **Green (AC-14).**
    - `PR-34` #1: the gates gave 37 + 14 tests, Images ran, and E2E gave `1 passed`. JUnit shows 52 tests.
    - Teardown ran in order: disconnect, then `down -v`, then the lock released.
    - A warm full pipeline (`PR-34` #4) took **2 min 23 s**.
  - **Two builds at once, second waits on the lock (AC-14).** One push started branch build `feat/002-e2e` #2 and `PR-34` #1 together (the PR opened while the branch build ran).
    - The branch build held `e2e-stack` from 23:36:07.
    - `PR-34` #1 logged "locked by … feat/002-e2e #2 … added into queue at position 0" at 23:36:42, and got the lock at 23:39:36.
    - Its `Timeout set to expire in 15 min` came at 23:39:49, after the lock, so the 3-minute wait didn't count against the timeout.
    - The lock was taken before the stage's agent, so no executor was held while waiting. Both builds were green.
  - **Fresh agent (AC-14).** The branch build found an empty `PLAYWRIGHT_BROWSERS_PATH`. It downloaded Chrome for Testing 159 and the headless shell itself in about 1 min 45 s (700 MB cache). Later runs install in about 1.4 s.
  - **Database stopped mid-run (`PR-34` #2, AC-16).** A watcher ran `docker stop senus-e2e-db-1` as soon as `senus-e2e-web-1` turned healthy.
    - Playwright: `Received string: "API: unavailable"` on the first run and both retries, so `1 failed`.
    - The trap printed `compose ps` and the logs (`503 (database_unavailable)`), then tore the stack down.
    - **31 artefacts** were archived, including `frontend/playwright-report/index.html` and `frontend/test-results/artifacts/…-retry1/trace.zip`, plus screenshots.
    - JUnit records 1 failure. The `Jenkins` check is `failure`, titled `E2E: …`.
  - **Aborted build (`PR-34` #3, then #5, AC-14).**
    - **#3 found a design gap.** It was aborted during `pnpm install`, while the stack was up, and left `senus-e2e-{db,api,web}`, `senus-e2e_pgdata` and `senus-e2e_default` behind. The abort kills the `docker exec`'d shell, and docker-workflow then stops the stage container, so bash never runs its EXIT trap.
    - The fix is `e2e.sh teardown`, from the stage's `post { always }` (design §6.4).
    - **#5,** aborted at the same point (23:54:52): "Aborted by Admin", then at 23:54:55 `teardown only`, then disconnect, then all 3 containers, the volume and the network removed, and only then the lock released.
    - After a normal run (#4), the post-teardown is a no-op of about 3 s.
  - **Nothing left over.** After every build, `docker ps -a`, `docker volume ls` and `docker network ls` show no `senus-e2e` item. The `senus_PR-34*` and `senus_feat_002-e2e*` workspaces hold 0 entries.
  - **Local mode unchanged.** `bash ci/scripts/e2e.sh`: project `senus`, base URL `http://127.0.0.1:3000`, `1 passed`, torn down, `.env` removed. It was run with `DB_PORT=55432`, because a native Windows PostgreSQL service holds host port 5432 on this machine. `e2e.sh teardown` exits 0, and an unknown argument exits 2.
  - **Deviations, recorded in design §2, §4, §6.1–§6.4:**
    1. **A separate compose project and no host ports in CI.** A CI run on project `senus` would `down -v` a developer's local stack on the shared engine. `ci/e2e/compose.ci.yml` uses `ports: !reset []`. The files are passed with `-f`, because `COMPOSE_FILE`'s separator differs on Windows. The `check-yaml` hook checks that file for syntax only (`--unsafe`), because it rejects `!reset`.
    2. **Teardown from `post`** (see #3 above).
    3. **`e2e-stack` declared in `casc.yaml`,** as design §4 listed. It wasn't there before T7. It is applied with a controller rebuild, not `down -v`, because no job changed.
    4. **pnpm is `--activate`d in both Node stage images.** Before, corepack's default (pnpm 12.23.0) was also downloaded into the T6 frontend image. The build now fails unless `pnpm --version` equals `PNPM_VERSION`.
    5. The disconnect runs only if the network still exists, so the post-teardown after a normal run shows no false "network not found" error.
  - **`/code-review` follow-ups (2 important, 5 nits):**
    - **Fixed (important):**
      - **A stack left by a crashed build** (where `post` couldn't run) would be reused. CI mode now runs `down` before `up`. Checked in `PR-34` #8: a `senus-e2e` stack was started by hand, and the build's `clean` step removed its 3 containers, volume, network and images, then passed on a fresh stack.
      - **A failing teardown would have skipped JUnit.** JUnit now publishes first.
    - **Fixed (nits):**
      - The post-teardown has its own 5-minute timeout, so it can't hold the lock for up to the build timeout.
      - `e2e.sh teardown` is CI-mode only. Locally it would have deleted the `senus` database, and it now exits 2 with an explanation.
      - CI-mode `down` adds `--rmi local`, so the `senus-e2e-*` images no longer pile up. The build cache stays: the next `up --build` was healthy in about 35 s.
      - The e2e image comment says exactly what is pinned. Debian packages follow the base's repo, as in the agent image.
    - **No action:** the reviewer ran before the docs commit; the spec updates are in this PR.
    - **Check builds:** `PR-34` #7 and #8 `SUCCESS`; a local `e2e.sh` still gives `1 passed`.
  - **CodeRabbit follow-ups on #34 (3 minor findings, all fixed):**
    1. **A dead build's stage container, still attached, kept the network alive through every later `down`.** The pre-clean now force-disconnects anything still attached and removes the network. Checked in `PR-34` #11 with a leftover stack plus a stand-in stage container (`t7-stale-stage`) attached:
       - `down` → "Network senus-e2e_default Resource is still in use";
       - `disconnect --force … t7-stale-stage`, then `network rm`;
       - a fresh network, `1 passed`, and the network removed at teardown.

       The stale container kept running, disconnected, as intended.
    2. **The post-teardown is in `finally`,** so it runs even if JUnit publishing throws. `PR-34` #10 `SUCCESS`, with the teardown logged.
    3. **The design §6.1 sketch now matches the `Jenkinsfile`.**
  - **CodeRabbit full review on #34 (2 more minor findings, both fixed):**
    1. **A failed `down` was discarded (`|| true`),** so a run whose tests passed could exit 0 with a leaked stack, and the pre-clean could start on top of leftovers.
       - After each `down`, `e2e.sh` now checks that project `senus`/`senus-e2e` has no containers or volumes left, and in CI mode no network.
       - A failed pre-clean stops before `up`. A failed final teardown fails the run, and an earlier failure keeps its own exit code. An absent stack is still a no-op.
       - To check it, a volume labelled with the project, which `down -v` can't remove, stood in for a failed removal:
         - **local:** `1 passed`, then `teardown failed: project senus still has … t7-fake-leftover`, so exit 1;
         - **CI (`PR-34` #14):** `clean failed: the previous senus-e2e stack couldn't be removed: t7-fake-leftover`, before `up`. Both teardowns reported it, and the `Jenkins` check is `failure` (`E2E: error in 'sh' step`).
       - On the normal path (`PR-34` #13) the build is `SUCCESS`, with no false leftovers.
       - **Follow-up (CodeRabbit on the fix):** a Docker listing that fails (an unreachable engine) no longer looks like an empty stack. `stack_leftovers` returns an error, the pre-clean stops, and the teardown reports `teardown unverified` and fails the run, keeping an earlier failure's code and still removing a generated `.env`. Checked locally with `DOCKER_HOST=tcp://127.0.0.1:1`: `teardown unverified: couldn't list project senus's resources`, exit 1, `.env` removed. A normal local run still gives `1 passed`, exit 0.
    2. **Artefacts were lost on a timeout.** A timeout leaves the build `ABORTED`, so the `failure` block didn't archive them before `cleanWs`. They are now archived on `unsuccessful` (FAILURE or ABORTED). Design sketch updated.

## Track D: merge gate and docs

- [x] **T8: Pre-publication audit.** No code. (SEN-34)
  - `gitleaks git --log-opts=--all`.
  - A history search for PDF/DOCX files, the brief files and `.claude/`.
  - A report on the issue.
  - **Founder step:** make the repository public.

  _ACs: AC-17 (precondition)._ _Check:_ the audit report is clean (or findings are fixed first); the repo is public.

  _Evidence (26 Nov; the repo was made public before 1 Dec). The full report is on SEN-34:_
  - **Scope: everything GitHub exposes.**
    - All 22 remote branches, plus the 34 PR refs (`refs/pull/*/head`), fetched explicitly. GitHub keeps closed PRs and deleted branches readable through those refs. That makes 116 commits: 84 non-merge commits and 32 merges.
    - Force-pushes: 0 (activity API), so no replaced commits are reachable only by SHA.
  - **gitleaks v8.30.0** (the pre-commit pin, run in Docker with `.gitleaks.toml`), `gitleaks git --log-opts=--all --redact`: 84 commits scanned (merges are skipped; their content is in their parents), **1 finding, a false positive**.
    - It is `generic-api-key` in `tasks.md:57`, commit `787160f`. That is T1's evidence quoting the made-up `token:<32 hex>` line planted to test the allowlist.
    - It matches none of the local secret files (compared by count, never printed). It is in 2 commits only: added by `787160f`, replaced by `208422c`.
    - No action. A history rewrite couldn't reach the PR refs anyway.
  - **Merge commits (added 1 Dec, after CodeRabbit on #35).** The 84-commit scan skipped the 32 merges. A merge could add content that is in neither parent (a conflict resolution), so this was checked separately, over the same scope (branches and all PR refs, now 123 commits):
    - `git diff-tree --cc` on every merge prints nothing, so **0 merges introduce content beyond their parents**;
    - `gitleaks git --log-opts="--all -m"` (each merge diffed against each parent) scanned **123 commits** and found only the same `787160f` false positive.
  - **Files:** no PDF/DOC/DOCX ever added. `Project-Context.md`, `Project-Requirements.md` and `.claude/` are never in any commit. No `data/`, `.env*` (apart from `.example`), key, certificate or `secrets/` file (apart from the README) was ever added. The largest blob is `pnpm-lock.yaml`, 181 KB.
  - **GitHub text** (every issue and PR body and comment, about 514 KB): no smee channel URL, no token-shaped string, no email address. The history only has smee placeholders.
  - **Founder decisions:**
    - Every commit carries the founder's personal email. It is accepted, because the PR refs keep it anyway; noreply settings are recommended for future commits.
    - Secret scanning and push protection are to be turned on after going public.
  - **Follow-up:** SEN-42 gitignores `.claude/` (never committed, but not ignored).
  - **Founder step done:** `gh repo view --json visibility` → `PUBLIC`.
- [x] **T9: Ruleset as code.** (SEN-38)
  - `ci/github/ruleset.json` (design §8).
  - `ci/scripts/apply-ruleset.sh`, idempotent.
  - Apply it **after founder confirmation**.

  _ACs: AC-17._ _Check:_
  - `gh api repos/…/rulesets` shows it;
  - running the script twice changes nothing;
  - a red-check PR can't merge without the admin bypass.

  _Evidence (1 Dec), PR #35:_
  - **Dry run first:** `apply-ruleset.sh --dry-run` → `"Require Jenkins check" (not present)`, `would create it`. It sends nothing. An unknown argument exits 2.
  - **Applied after founder confirmation:** `created: id 28479005`, then `verified: the live ruleset matches ci/github/ruleset.json`.
  - **Idempotent:** a second run and a dry run both printed `up to date: nothing to change`, and `updated_at` stayed at the creation time (`13:24:57`).
  - **`gh api repos/…/rulesets`:** `28479005 Require Jenkins check active`, with:
    - `include: [refs/heads/dev, refs/heads/main]`;
    - `required_status_checks: [{context: Jenkins}]`, `strict: false`;
    - `bypass_actors: [{actor_id: 5, RepositoryRole, pull_request}]`.

    The founder's `current_user_can_bypass` is `pull_requests_only`, which confirms actor 5 is the admin role, bypassing only when merging a PR. `rules/branches/dev` and `…/main` each apply exactly that rule.
  - **Red check blocks the merge (AC-17).** Throwaway PR #36 (closed, branch deleted) had a deliberately failing test: `Jenkins` `failure`, `mergeStateStatus: BLOCKED`. It wasn't merged to test this: as admin, a merge could have bypassed the rule silently and put a failing test on `dev`. GitHub's own verdict is the evidence.
  - **Green check passes.** #35: `Jenkins` `success`, `mergeStateStatus: CLEAN`.
  - **T4's orphaned `queued` run doesn't block (design §5).** #35's head `8de019b` has two `Jenkins` runs, `completed/success` and an orphaned `queued`, and it is still `CLEAN`, so the ruleset reads the latest run. `5a59f15` (T7) shows the other direction: a later red run replaced an earlier green one.
  - **Note:** the REST `commits/…/check-runs` endpoint defaults to `filter=latest` and hides superseded and orphaned runs. Use `?filter=all` to see them.
  - **The admin bypass is verified only through the ruleset API,** `current_user_can_bypass: pull_requests_only`. No bypass merge was attempted, for the reason above. GraphQL's `viewerCanMergeAsAdmin` is `false` on both PRs, because it reports classic branch protection's admin override, not ruleset bypass; there is no PR-level field for ruleset bypass. T10's runbook should have the founder confirm the merge box offers "Merge without waiting for requirements to be met (bypass rules)" on a blocked PR.
  - **Hardened after `/code-review` (founder decisions, 1 Dec).**
    - The founder added `deletion`, `non_fast_forward` and `pull_request` (0 approvals) rules, and pinned the check to the GitHub App (`integration_id: 5912287`).
    - The dry run against the live ruleset showed the drift and exited 3. The apply updated it, but the read-back failed: GitHub had added 2 default `pull_request` parameters (`required_reviewers: []`, `require_extra_approval_for_unattributed_changes: true`), so a second run would send it again. **This is the check working as intended.**
    - With those defaults written into the file, the dry run, the apply and a second apply all print `up to date: nothing to change` and exit 0. `updated_at` stays at `13:46:09`.
    - Under the hardened rules, #35 (green, from App 5912287) is `CLEAN`. So the PR rule needs no review, the pin matches the real check, and the `unattributed changes` default blocks nothing. #37 was `BLOCKED` only while its build ran.
    - Script nits fixed at the same time: the dry run exits 3 on drift, the comparison ignores array order, there is an admin check up front, and the name is read with gh's jq instead of `sed`. `strict: false` is kept, with the reason in design §8.
- [x] **T10: Runbook, PR template and docs.** (SEN-39, PR #44)
  - `docs/runbooks/ci.md` covering start/stop/update, failed checks, recovery (scan, redelivery, Build Now), the CI bypass with the ADR-0007 recovery path, and disk pruning.
  - `.github/pull_request_template.md`.
  - A README **CI** section.
  - CLAUDE.md §13 Jenkins commands.
  - `docs/ai-workflow.md` entry.

  _ACs: AC-18, AC-19._ _Check:_ review; following the README CI section on a clean checkout brings Jenkins up.
  - **Done, 4 Dec.** `docs/runbooks/ci.md` §1–§7, the PR template, the README CI section and the CLAUDE.md §13 commands.
  - **Clean-checkout check:** a fresh clone of this branch at `3eed710` (no secrets, no `.env`). Following the README CI section (step 1's secrets copied in, then step 2's command) brought Jenkins up in 157 s: controller and agent healthy, smee connected, anonymous 403, the `senus` job with 20 branch and PR jobs. The clone and its copied secrets were deleted afterwards. Details: `requirements.md` §Verification, AC-19.
  - Lessons from this sprint are written into the runbook: don't run `up --build` during a build (PR-39 #1 was stranded); list unresolved CodeRabbit threads directly.

## Track E: verification

- [x] **T11: End-to-end verification and sign-off.** (SEN-40, PR #44)
  - The full pipeline green on a real PR into `dev`, with warm and cold durations recorded (warm < 15 min).
  - The AC-9 recovery cases on the pinned plugins:
    - push while Jenkins is down, then start it;
    - Scan Now;
    - redelivery;
    - Build Now re-publishes a missing check.
  - The remaining AC-16 checks.
  - Fill in `requirements.md` §Verification with every AC ticked, then mark the spec **Shipped** and Project 002 Completed.

  _ACs: AC-9, AC-20, all._
  - **Done, 4 Dec, on PR #44.** All evidence is in `requirements.md` §Verification:
    - **Warm build:** 3 min 43 s.
    - **Cold build:** 18 min 51 s, after deleting all build cache and the project's images.
    - **(a)** push while down: branch indexing built it at start-up.
    - **(b)** Scan Now: "Changes detected … Scheduled build".
    - **(c)** redelivery: one forwarded POST, "Pull request #44 updated".
    - **(d)** Build Now: PR-39 #1 → #2.
    - **AC-16:** throwaway PR #46 went red with its stage named (`b27610f`), then green once fixed (`17c65e0`). PR #45 showed the red step earlier.
  - **Deviations:**
    1. **Cold builds:** `docker builder prune -f` keeps cache that existing images still use, so a cold build also needs `prune -a` and removing the project's images.
    2. **Redelivery:** CodeRabbit's PR-description edits send `pull_request` events that also build an unbuilt head, so the redelivery and Scan Now drills keep the relay down until those edits are lost.
    3. **AC-16:** a type error stood in for a lint error, which the pre-commit hook blocks. AC-16's wording is amended to match.

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1 | T1, T2 |
| AC-2, AC-3 | T4 |
| AC-4 | T1, T2 |
| AC-5, AC-6 | T3 |
| AC-7, AC-8, AC-10 | T4 |
| AC-9 | T4 (config), T11 (verification) |
| AC-11, AC-12, AC-13 | T6 |
| AC-14 | T7 |
| AC-15 | T5, T6 |
| AC-16 | T6, T7, T11 |
| AC-17 | T8, T9 |
| AC-18 | T0, T10 |
| AC-19 | T10 |
| AC-20 | T11 |
| NFR-1 | T3 and every task |
| NFR-2 | T1, T2, T6, T7 |
| NFR-3 | T2, T6, T7 |
| NFR-4 | every task |
