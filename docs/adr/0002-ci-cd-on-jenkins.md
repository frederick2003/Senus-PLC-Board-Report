# ADR-0002: CI/CD on Jenkins, configured as code, local first and then on EC2

| | |
| --- | --- |
| **Status** | Superseded in part by [ADR-0007](0007-recovery-from-a-red-post-bypass-build.md), [ADR-0009](0009-host-on-one-ec2-instance-with-compose.md) |
| **Date** | 23 Nov 2026 |
| **Deciders** | Founder (with Claude Code drafting) |
| **Linear** | SEN-19 |

## Context

Every PR needs automated checks, and merges to `main` need a deploy path (CLAUDE.md §9 and §11). Spec 001 already wrote the checks as plain scripts that run the same way anywhere: `ci/scripts/backend-check.sh`, `frontend-check.sh` and `e2e.sh`. What's missing is a server that runs them on every push and reports the result to GitHub.

Constraints:

- **The assessing company uses Jenkins**, so the CI must show Jenkins good practice rather than the easiest option.
- **It must be rebuildable from the repo.** Assessors may clone it, and nothing should depend on clicks in a web UI.
- **AWS doesn't exist yet.** Spec 003 (AWS foundation) and ADR-0003 (Terraform or CDK) come in Sprint 2. Spec 002 has to work this sprint with no AWS spend.
- **The checks need a Docker engine.** Backend integration tests start Postgres with testcontainers, and `e2e.sh` runs the full docker compose stack. Spec 001 (T6, T15) found that inside a container, testcontainers only reaches the database when `TESTCONTAINERS_HOST_OVERRIDE` is set, and a fresh Linux agent needs `pnpm test:e2e:install`.
- **It must be cheap.** The project has a single developer, and CI is idle most of the day.

## Options considered

| Option | For | Against |
| --- | --- | --- |
| **Jenkins, config as code (chosen)** | It's the assessor's tool. JCasC and a declarative `Jenkinsfile` make it reproducible. Docker agents match local runs | We run and patch the controller ourselves. More setup than a hosted CI |
| GitHub Actions | Zero infrastructure. Native PR checks | Not what the assessor uses, so it shows nothing about Jenkins |
| Jenkins configured in the UI | Fastest first build | Can't be rebuilt or reviewed. Breaks CLAUDE.md §11 |
| *Hosting:* EC2 from day one | Real webhooks and status checks now | About €25–35 a month while running. Built by hand before the IaC tool is chosen, so spec 003 would have to adopt it |
| *Agent Docker:* Docker-in-Docker sidecar | Each build gets its own Docker engine | Needs privileged containers. Image cache starts cold every build. Harder networking for testcontainers |
| *Triggers:* poll GitHub as the main trigger | Nothing extra to run | Builds start minutes late, and frequent polling uses up the GitHub API quota. An hourly scan is kept as a backstop for missed webhooks (point 5) |
| *GitHub auth:* personal access token | Quick to create | A long-lived token tied to one person. Basic commit statuses only. Lower rate limits |

## Decision

We run CI/CD on **Jenkins LTS**, and every part of it is defined in the repo.

1. **The controller is configured as code.** `ci/jenkins/` holds:
   - a `Dockerfile` based on a pinned `jenkins/jenkins:<lts>-jdk21` image;
   - `plugins.txt` with exact plugin versions;
   - `casc.yaml` (Configuration as Code), which defines security, credentials references, agents and a **multibranch pipeline** job that uses the GitHub Branch Source plugin.

   Nothing is configured in the UI. If the controller is lost, we rebuild it from these files.
2. **Builds never run on the controller.** The controller has 0 executors. One permanent **agent container** connects to it, and the pipeline's stages run in throwaway Docker containers on that agent (`agent { docker { image … } }`). Each stage calls a `ci/scripts/*.sh` script, so the `Jenkinsfile` stays thin and every stage can be run locally.
3. **Agents use the host's Docker engine.** The agent mounts the host's `/var/run/docker.sock` ("Docker outside of Docker"), and backend stages set `TESTCONTAINERS_HOST_OVERRIDE`. This keeps builds fast and the image cache warm.
4. **It runs locally first, then moves to EC2.**
   - **Sprint 1 (spec 002):** the controller, the agent and a webhook relay run as a separate docker compose stack on the developer's machine (`ci/jenkins/docker-compose.yml`), alongside the app stack.
   - **Sprint 2 (spec 003):** the same image and `casc.yaml` move to an EC2 instance, provisioned by the IaC tool from ADR-0003. The instance has an **IAM instance role**, so Jenkins stores no AWS keys. It is stopped when idle, and webhooks are delivered straight to it over HTTPS.
5. **Locally, GitHub webhooks reach Jenkins through a relay.** A `smee-client` container forwards events from a smee.io channel to the controller's `/github-webhook/` endpoint. On EC2, only the webhook URL changes.
   - **Signature check:** GitHub signs each delivery with an HMAC-SHA256 of the payload, keyed with the webhook secret (the `X-Hub-Signature-256` header). The secret itself is never sent. Jenkins recomputes the signature with its copy of the secret and rejects any delivery that doesn't match, so forged or altered events are dropped.
   - **Missed events:** GitHub does not retry a failed delivery. Events are lost while the local machine is off, while the EC2 instance is stopped, or if the relay drops one. The webhook is therefore the fast path, not the only path:
     - **Backstop:** the multibranch job also runs a periodic branch scan, every 1 hour (JCasC `periodicFolderTrigger`). The scan compares each branch and PR head with the last commit built, and builds anything new. A missed event is therefore recovered within an hour of Jenkins being up, including right after the EC2 instance starts.
     - **Manual step (head never built):** when a PR's required `Jenkins` check run is missing or stuck at "Expected", and Jenkins has no build for the PR's current head commit, the developer either clicks **Scan Multibranch Pipeline Now** on the job, or redelivers the event from the GitHub App's *Advanced → Recent deliveries* page. A failed delivery shows there with its error.
     - **Manual step (build ran but posted no check):** if Jenkins already built the current head but the check run is missing (for example, posting it to GitHub failed), a rescan or redelivery won't help, because both skip a commit that has already been built. Instead, click **Build Now** on the PR's branch job. That rebuilds the same commit and posts its check run. Spec 002 confirms this behaviour on the pinned plugin versions.
6. **Jenkins talks to GitHub as a GitHub App.** A private GitHub App, installed only on this repo, gives Jenkins short-lived tokens. It reports each build as a **check run** on the PR, and the PR gate requires that check. The App's private key and the webhook secret are the only credentials Jenkins stores:
   - **Locally:** JCasC reads them from git-ignored files or environment variables.
   - **On EC2:** they come from AWS Secrets Manager or SSM.

   In Pipeline steps, they are used only through `withCredentials`. The GitHub plugins use them directly for branch indexing and webhook validation. They are never echoed.
7. **What the pipeline runs:**
   - **On every PR and branch:** the backend and frontend gates as `parallel` stages, then image builds, then `e2e.sh`, with JUnit and coverage reports published.
   - **On merge to `main` (CD, once spec 003 exists):** push images to ECR, run migrations as a one-off ECS task, deploy, smoke-test the live URL, and require a manual `input` approval before any infrastructure apply.

Spec 002 fixes the exact versions (Jenkins LTS, plugins, agent image) and the stage list.

## Consequences

- **Easier:**
  - CI can be rebuilt from the repo.
  - The checks are the same scripts developers run, so "passes locally, fails in CI" is rare.
  - Moving to EC2 is a hosting change, not a redesign.
  - No AWS spend this sprint.
- **Accepted risk: the Docker socket.** A build can control the host's Docker engine, so a malicious PR could reach the host. We accept this because the repo has a single owner, Jenkins only builds branches and PRs from this repo (not forks), and on EC2 the instance does nothing but CI. If the repo ever accepts outside contributors, revisit this decision: switch to rootless or Docker-in-Docker agents, or require approval before building fork PRs.
- **Accepted risk: smee.io.** smee.io is a public relay. Anyone who knows the channel URL can read the webhook payloads, which hold repo metadata but no code or secrets. So the channel URL is treated as a secret (git-ignored env), and the webhook secret stops forged events. The relay goes away when Jenkins moves to EC2.
- **Merge gate and the offline exception.** Spec 002 adds a **repository ruleset** on `dev` and `main` that requires the `Jenkins` check run. Its only bypass actor is the **Repository admin** role, with bypass mode *pull requests only*. A ruleset is used instead of classic branch protection because, when classic protection is set to cover administrators, nobody can bypass it, and when it isn't, any admin push skips it without trace. With the ruleset, a bypass is an explicit merge action that GitHub logs in the ruleset's insights. From then on, nothing merges without a green `Jenkins` check, with one exception:
  - **When:** only while Jenkins runs on the developer's machine (until spec 003 moves it to EC2), and only when the controller can't be started at all. If Jenkins is just stopped, start it and let it build.
  - **Who:** only the founder, as the repository admin, using the ruleset's bypass when merging the PR ("Merge without waiting for requirements to be met"). Agents never bypass the check and never merge with `--admin`. Agents act with the founder's GitHub credentials, so this is enforced by this rule and by CLAUDE.md §9, not by permissions.
  - **Precondition and record:** all three gates must **pass** at the PR's head SHA when run locally: `bash ci/scripts/backend-check.sh`, `frontend-check.sh` and `e2e.sh`. Any failure, or a head SHA that has changed since the run, rules out the bypass. The PR description gets a **CI bypass** section with the reason, the head SHA, and each script's exit code (all 0) and test counts. CodeRabbit comments must still be resolved.
  - **Freeze until verified:** after a bypass, the PR's **target branch** (`dev`, or `main` for a release PR) is frozen. Nothing else merges into it, whether by bypass or with a green check, until Jenkins has built the bypassed merge commit on that branch. Jenkins builds only a branch's latest commit, and the freeze keeps the bypassed commit as the latest one. So the hourly scan, or **Build Now** on that branch's job, builds exactly that commit. Link the build from the PR's CI bypass section; the freeze lifts when the build is green. If the build is red, a `Bug` issue is opened and fixed first, and the freeze stays until a green build. If Jenkins stays down, the branch stays frozen until Jenkins is restored.

  The exception ends when Jenkins runs on EC2. Until spec 002 adds the required check, the local gate scripts are the gate, as they were in Sprint 0.
- **Accepted risk: missed webhooks.** A commit pushed while Jenkins is down gets no build until the hourly scan or a manual rescan (point 5). It can't be merged unnoticed: the PR's required check stays at "Expected" and blocks the merge. The cost is up to an hour's delay, and a small amount of GitHub App API quota for the hourly scan, which is far under its limits.
- **Harder:**
  - While Jenkins runs locally, CI only works when the developer's machine is on.
  - We have to keep the controller and plugins patched. Plugin versions are pinned and updated on purpose.
- **Changes elsewhere:**
  - CLAUDE.md §11's credentials line changes from "GitHub token" to "GitHub App private key and webhook secret".
  - The GitHub App needs creating and installing in the browser, which is a founder step. Spec 002 includes it.
- **Follow-up:**
  - Spec 002 (Jenkins CI pipeline) implements points 1–3, 5, 6 and the CI half of point 7.
  - Spec 003 (AWS foundation, after ADR-0003) implements the EC2 half of point 4.
  - CD lands with the deploy work (roadmap Sprint 6).
