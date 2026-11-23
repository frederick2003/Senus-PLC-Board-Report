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

- [ ] **T0: ADR-0007, recovery from a red post-bypass build** (SEN-29).
  - Write `docs/adr/0007-…md`: the fix PR may merge with a green `Jenkins` check, never by bypass, and the freeze lifts when the resulting head builds green.
  - Change ADR-0002's status line to "Superseded in part by ADR-0007". Nothing else in ADR-0002 changes.
  - Update the ADR index and CLAUDE.md §9.

  _ACs: AC-18 (enables)._ _Check:_ CodeRabbit is clean; ADR-0002's diff touches only its status line.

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
- [ ] **T2: SSH agent with Docker.**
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
- [ ] **T3: Secrets, smee and the GitHub App runbook.**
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
- [ ] **T4: Multibranch job and GitHub integration.**
  - `jobs/senus.groovy` via job-dsl: App credentials, branch and PR (head) discovery, no forks, `gitHubStatusChecks` named `Jenkins`, `gitHubNotificationsSkip`, `periodicFolderTrigger 1h`.
  - The webhook secret in `gitHubPluginConfig`.
  - A placeholder `Jenkinsfile` that only echoes, replaced in T6.

  _ACs: AC-2, AC-3, AC-7, AC-8, AC-10._ _Check:_
  - clean `up`: the job exists and has scanned;
  - JCasC export diff before and after `down -v`/`up`;
  - push to build start ≤ 60 s;
  - a forged `curl` delivery is rejected;
  - a PR shows the `Jenkins` check;
  - the job config has no fork trait.

## Track B: reports (parallel with Track A)

- [ ] **T5: Test and coverage reports from the gates.**
  - Add `pytest-cov`. `backend-check.sh` writes `backend/test-results/{junit,coverage}.xml`.
  - Add `@vitest/coverage-v8`. The Vitest config writes `frontend/test-results/junit.xml` and `frontend/coverage/cobertura-coverage.xml`.
  - `.gitignore` updated.

  _ACs: AC-15 (part)._ _Check:_
  - both gate scripts still pass locally, with the same test counts (37 and 14);
  - the four report files exist and parse;
  - `git status` is clean after a run.

## Track C: pipeline

- [ ] **T6: Stage images and the Jenkinsfile (gates and images).**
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
- [ ] **T7: E2E stage.**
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

## Track D: merge gate and docs

- [ ] **T8: Pre-publication audit.** No code.
  - `gitleaks git --log-opts=--all`.
  - A history search for PDF/DOCX files, the brief files and `.claude/`.
  - A report on the issue.
  - **Founder step:** make the repository public.

  _ACs: AC-17 (precondition)._ _Check:_ the audit report is clean (or findings are fixed first); the repo is public.
- [ ] **T9: Ruleset as code.**
  - `ci/github/ruleset.json` (design §8).
  - `ci/scripts/apply-ruleset.sh`, idempotent.
  - Apply it **after founder confirmation**.

  _ACs: AC-17._ _Check:_
  - `gh api repos/…/rulesets` shows it;
  - running the script twice changes nothing;
  - a red-check PR can't merge without the admin bypass.
- [ ] **T10: Runbook, PR template and docs.**
  - `docs/runbooks/ci.md` covering start/stop/update, failed checks, recovery (scan, redelivery, Build Now), the CI bypass with the ADR-0007 recovery path, and disk pruning.
  - `.github/pull_request_template.md`.
  - A README **CI** section.
  - CLAUDE.md §13 Jenkins commands.
  - `docs/ai-workflow.md` entry.

  _ACs: AC-18, AC-19._ _Check:_ review; following the README CI section on a clean checkout brings Jenkins up.

## Track E: verification

- [ ] **T11: End-to-end verification and sign-off.**
  - The full pipeline green on a real PR into `dev`, with warm and cold durations recorded (warm < 15 min).
  - The AC-9 recovery cases on the pinned plugins:
    - push while Jenkins is down, then start it;
    - Scan Now;
    - redelivery;
    - Build Now re-publishes a missing check.
  - The remaining AC-16 checks.
  - Fill in `requirements.md` §Verification with every AC ticked, then mark the spec **Shipped** and Project 002 Completed.

  _ACs: AC-9, AC-20, all._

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
