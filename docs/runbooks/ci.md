# Runbook: CI with local Jenkins

Day-to-day use of the Jenkins CI from spec 002 (ADR-0002, ADR-0009). Jenkins runs on the founder's machine in Docker and stays local until after submission. First-time setup of the GitHub App and the webhook relay is in [`jenkins-github-app.md`](jenkins-github-app.md).

## 1. What runs where

| Part | Where | Notes |
| --- | --- | --- |
| Controller | `senus-ci-controller-1`, <http://127.0.0.1:8080> | Configured entirely from `ci/jenkins/controller/` (JCasC). Runs no builds |
| Agent | `senus-ci-agent-1` | 2 executors, using the host's Docker socket. Every stage runs in a throwaway container from `ci/images/` |
| Relay | `senus-ci-smee-1` | Forwards GitHub webhooks from smee.io to the controller |
| Job | `senus` (multibranch) | Builds branches and PRs from this repo; scans every hour as a backstop |

**Sign in** as `admin`. The password is in `ci/jenkins/secrets/admin-password` (git-ignored); read it with `cat`, and don't paste it anywhere.

## 2. Start, stop and update

```bash
docker compose -f ci/jenkins/docker-compose.yml up -d --build --wait   # start (or apply changes)
docker compose -f ci/jenkins/docker-compose.yml down                   # stop; keeps jobs and history
docker compose -f ci/jenkins/docker-compose.yml logs -f controller     # or: agent, smee
```

- **Before running `up --build`, check that no build is running** (Jenkins home page, *Build Executor Status*). `up --build` can recreate the controller, and a build that was starting then is stranded. Its log stops at `Obtained Jenkinsfile`, then ends with `Failed to load program`, and its check stays `queued`. That happened to PR-39 #1 on 3 Dec. Fix: abort the stranded build if it's still running, then **Build Now** on that job.
- **Orphaned stage containers (SEN-57):** a build force-killed mid-stage, e.g. aborted by a newer push, can leave its stage container running. While no build runs, `docker ps` should show only `senus-ci-*` containers. Remove any other container that belongs to a finished build with `docker rm -f <name>`.
- **Plugin or image updates:** change `ci/jenkins/controller/plugins.txt` or a Dockerfile in a PR. `bash ci/scripts/check-plugin-pins.sh` checks the pins. After it merges, run `up -d --build --wait` while idle.
- **Adding, removing or renaming a job** in `ci/jenkins/controller/jobs/` needs a full reset: `down -v`, then `up`. That deletes build history (decision of 25 Nov, spec 002 design §4).
- **After a restart**, Jenkins indexes branches and builds any head it hasn't built, so pushes made while it was down get their checks without a manual step.

## 3. Reading a failed check

1. On the PR, the `Jenkins` check's title names the failing stage, e.g. `Gates/Backend: error in 'sh' step`. Its summary names the step.
2. **Details** opens the Jenkins build:
   - **Tests:** JUnit results from pytest, Vitest and Playwright.
   - **Coverage:** backend and frontend reports. Coverage is reported, not enforced.
   - **Artefacts:** on an E2E failure, `playwright-report/` and traces.
   - **Console:** every line is timestamped. A stage timeout says `Timeout has been exceeded` and names the stage.
3. Reproduce locally with the same script: `bash ci/scripts/backend-check.sh`, `frontend-check.sh` or `e2e.sh`.
   - **`e2e.sh` deletes the local app stack's database volume when it finishes** (README §2). Before running it, stop work you need in the local stack, or run it on a machine whose app data doesn't matter.
4. **A timeout on a trivial test, with every step slow** (`tsc` taking 40 s or more), is host load rather than a code failure. See SEN-44, and re-run with **Build Now**.

## 4. Recovery: a PR has no check, or it's stuck

| Symptom | Cause | Fix |
| --- | --- | --- |
| Check missing or `Expected`; Jenkins was down | The push's webhook was lost | Start Jenkins. Branch indexing at start-up builds the unbuilt head. The hourly scan is the backstop |
| Check missing; Jenkins was up | A webhook wasn't delivered | **Scan Multibranch Pipeline Now** on the `senus` job, or **Redeliver** the event from the GitHub App's *Advanced → Recent deliveries* |
| Build ran, but the check is missing or stuck at `queued` | Posting the check failed, or the build was stranded (§2) | **Build Now** on the PR's job. It rebuilds the same commit and posts a new check |

Two diagnostics:
- **What Jenkins received:** `docker compose -f ci/jenkins/docker-compose.yml logs smee` shows each forwarded POST and the controller's status code. GitHub's *Recent deliveries* only shows smee.io's response, which is always 200.
- **Orphaned `queued` check runs:** each build leaves one beside the real one. The ruleset reads the latest, so they don't block merges.

## 5. The CI bypass (founder only)

The `Jenkins` check is required on `dev` and `main` (repository ruleset, `ci/github/ruleset.json`). Only the founder may bypass it, under CLAUDE.md §9, ADR-0002 and ADR-0007. **Agents never bypass and never merge with `--admin`.**

1. **When:** only when Jenkins **can't be started at all**. If it's just stopped, start it and let it build.
2. **Precondition** (`e2e.sh` deletes the local app stack's database volume; see §3 first): at the PR's head SHA, all three gates pass locally: `bash ci/scripts/backend-check.sh`, `bash ci/scripts/frontend-check.sh` and `bash ci/scripts/e2e.sh`. Any failure, or a newer head, rules the bypass out.
3. **Record:** fill in the PR template's **CI bypass** section with the reason, the head SHA, and each script's exit code and test counts. CodeRabbit comments must still be resolved.
4. **Merge** with "Merge without waiting for requirements to be met (bypass rules)".
5. **Freeze the target branch.** Nothing else merges into it until Jenkins builds the bypassed merge commit green: start Jenkins, then let the hourly scan or **Build Now** on that branch's job build it. Link the build in the PR's CI bypass section; the freeze then lifts.
6. **If that build is red** (ADR-0007):
   1. Open a `Bug` issue for it.
   2. Only **fix PRs** may merge. Each is cut **from the frozen branch**, and merges with a **green** check, never by bypass.
   3. The freeze lifts when the branch's new head builds green.
   4. A fix to `main` goes back into `dev` by PR.
   5. Record each fix PR and the green build in the bypassed PR's CI bypass section.

## 6. Disk space

Builds accumulate images, build cache and dependency caches. Check with `docker system df`. Prune only while no build is running:

```bash
docker builder prune -f      # build cache: the next image builds are cold (slower)
docker image prune -f        # dangling images only
docker compose -f ci/jenkins/docker-compose.yml exec agent rm -rf /home/jenkins/agent/caches/uv /home/jenkins/agent/caches/pnpm
```

- The third command clears the dependency caches that stages share; the next build reinstalls everything.
- **Never run `docker volume prune` without checking first.** It can delete `jenkins_home` while Jenkins is stopped, or the app stack's `pgdata`.

## 7. Reviews

- **CodeRabbit** reviews every PR into `dev` and `main`.
- **Before calling a PR clean, list its unresolved threads directly** (GraphQL `reviewThreads`, `isResolved == false`). Don't filter comments by time: that misses comments CodeRabbit posted on an older commit.
- **Also read each review's body.** "Architecture findings" and "Outside diff range" items never become threads.
- **After several pushes CodeRabbit pauses itself.** Comment `@coderabbitai review`, and check "Last reviewed commit" before merging. It won't review a PR that's already merged.
