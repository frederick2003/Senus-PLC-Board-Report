# 002: Jenkins CI pipeline: Design

| | |
| --- | --- |
| **Status** | In review, 23 Nov 2026 |
| **Requirements** | [requirements.md](requirements.md) |
| **Decisions** | ADR-0002 (CI/CD on Jenkins); ADR-0007 (post-bypass recovery, SEN-29) |

## 1. Overview

```mermaid
flowchart LR
  gh[GitHub<br/>App + webhooks] -- "push / PR events<br/>X-Hub-Signature-256" --> smee[(smee.io channel)]
  smee --> smeec[smee: smee-client]
  smeec -- "POST /github-webhook/" --> ctl[controller<br/>Jenkins LTS, 0 executors<br/>127.0.0.1:8080]
  ctl -- "SSH, compose network" --> agent[agent<br/>ssh-agent + Docker CLI<br/>2 executors]
  ctl -- "check runs (Checks API)<br/>branch indexing" --> gh
  agent -- "/var/run/docker.sock" --> engine[(Host Docker engine)]
  engine --> stages[Stage containers<br/>backend / frontend / docker / e2e]
  engine --> e2e[(E2E compose stack<br/>db + api + web)]
  engine --> tc[(testcontainers<br/>Postgres)]
```

Jenkins runs as its own compose stack, `ci/jenkins/docker-compose.yml` (project name `senus-ci`), next to the app stack. All three of its containers, and every container a build starts, run on the **host's** Docker engine (ADR-0002 §3). Nothing in this design is specific to Windows, so spec 003 can move the same files to a Linux EC2 host (NFR-3).

## 2. Repository additions

```
Jenkinsfile                          declarative pipeline (§6)
.github/pull_request_template.md     spec, ACs, optional CI bypass section (AC-18)
ci/
  jenkins/
    docker-compose.yml               controller, agent, smee (§3)
    .env.example                     JENKINS_PORT, SMEE_URL, GITHUB_APP_ID, … (placeholders)
    init-secrets.sh                  creates secrets/ with an admin password, an agent SSH key pair and the webhook secret
    secrets/                         git-ignored: admin-password, agent-ssh-key, github-app-key.pem, webhook-secret
    controller/
      Dockerfile                     FROM jenkins/jenkins:<LTS>-jdk21, plugins installed at build time
      plugins.txt                    exact plugin versions (§4)
      casc.yaml                      JCasC: security, credentials, agent node, GitHub, job, locks (§4)
      jobs/senus.groovy              job-dsl seed for the multibranch job (§5)
    agent/
      Dockerfile                     FROM jenkins/ssh-agent:<tag>, plus the Docker CLI and compose plugin
      entrypoint.sh                  adds jenkins to the Docker socket's group, then starts sshd
    smee/
      Dockerfile                     FROM node:<pinned>-alpine, smee-client from package-lock.json (T3)
      relay.mjs                      starts the client with a logger that redacts the channel URL
      package.json, package-lock.json
      entrypoint.sh                  relays SMEE_URL to the controller, or idles while it is unset
  images/
    backend/Dockerfile               python:3.12.16-slim-trixie + uv 0.13.7
    frontend/Dockerfile              node:24.22.3-trixie-slim + corepack pnpm
    e2e/Dockerfile                   node:24.22.3-trixie-slim + Docker CLI/compose + Playwright system deps
    docker/Dockerfile                docker:<28.x>-cli (image builds only)
  e2e/
    compose.ci.yml                   CI-only compose override: removes the host ports (§6.3, T7)
  github/
    ruleset.json                     required `Jenkins` check on dev and main (§8)
  scripts/
    build-images.sh                  new: docker build --target runtime for api and web
    check-plugin-pins.sh             new: fails if any plugins.txt line lacks an exact version
    apply-ruleset.sh                 new: idempotent create-or-update of ci/github/ruleset.json
    backend-check.sh                 changed: JUnit + coverage output (§7)
    frontend-check.sh                unchanged; Vitest config writes the reports (§7)
    e2e.sh                           changed: CI network attach mode (§6.3)
docs/runbooks/
  jenkins-github-app.md              founder steps: create and install the GitHub App (AC-6)
  ci.md                              daily use: start/stop, failed checks, recovery, CI bypass (AC-18, AC-19)
```

`.gitleaks.toml` (added in T1) keeps gitleaks' default rules and adds one allowlist. It applies only to the `generic-api-key` rule, and only to a finding that is exactly a plugin pin (`name:version`), because pins like `workflow-api:1429.v7a_…` look like keys. Specific rules (GitHub, AWS, Slack tokens…) still apply everywhere.

`.gitignore` gains `ci/jenkins/secrets/*` (keeping a `README.md` in it), `ci/jenkins/.env`, `backend/test-results/` and `frontend/coverage/` (already ignored).

## 3. Containers (AC-1, AC-2, AC-4)

| Service | Image | Notes |
| --- | --- | --- |
| `controller` | `ci/jenkins/controller/Dockerfile` | `JAVA_OPTS=-Djenkins.install.runSetupWizard=false`. `CASC_JENKINS_CONFIG=/var/jenkins_home/casc.yaml` (copied into the image). Docker secrets are mounted at `/run/secrets`, which JCasC reads by default. Port `127.0.0.1:${JENKINS_PORT:-8080}:8080`. The `jenkins_home` volume holds build history only, never configuration. Healthcheck: `curl -fsS http://localhost:8080/login`. |
| `agent` | `ci/jenkins/agent/Dockerfile` | `jenkins/ssh-agent` with the Docker CLI and compose plugin from Docker's apt repo, pinned. `JENKINS_AGENT_SSH_PUBKEY` from `secrets/agent-ssh-key.pub`. Mounts `/var/run/docker.sock` and the **named volume** `agent_work` at `/home/jenkins/agent`. No published ports. |
| `smee` | `senus-ci-smee:local`, built from `ci/jenkins/smee/` (T3): `node:22.23.5-alpine` pinned by digest, and `smee-client` 5.0.0 with its dependencies locked by `package-lock.json`. There is no maintained official image. | It relays `${SMEE_URL}` to `http://controller:8080/github-webhook/?`. It relays requests unchanged, headers included, so GitHub's signature reaches Jenkins intact. **The target ends in `/?` on purpose:** smee-client 5 strips a trailing `/`, and Jenkins redirects `/github-webhook` to `/github-webhook/`, which turns the POST into a GET that the GitHub plugin rejects (found in T3). While `SMEE_URL` is unset, the relay logs a warning and idles, so the stack still starts without a smee channel and builds are found only by scans (§9). Since T4 the controller itself needs the GitHub App to start (§4). It runs as the unprivileged `node` user and publishes no ports. The client is started by `relay.mjs` rather than its CLI, with a logger that redacts any smee channel URL, because the stock client logs the URL it connects to (CWE-532, CodeRabbit on PR #26). |

**Why an SSH agent.** An inbound (JNLP or WebSocket) agent needs a secret that Jenkins derives from the controller's identity key. That key changes on every clean rebuild, so the agent would have to fetch the secret through the API at startup. With an SSH agent, the controller connects using a key pair from `secrets/` that JCasC registers as a credential. A rebuild then needs no handshake, which is what AC-3 requires. The connection stays inside the compose network, so nothing is exposed. AC-4 originally said the agent connects over WebSocket. It now says SSH, and the change is recorded as decision 8 in `requirements.md`.

**Docker socket permissions.** `entrypoint.sh` reads the socket's group ID (`stat -c %g /var/run/docker.sock`), creates or reuses a group with that ID, adds `jenkins` to it, and then hands over to the image's sshd entrypoint. The agent user stays `jenkins` (uid 1000), not root. Builds already have full control of the host's Docker engine (the accepted risk in ADR-0002), so running as non-root mainly prevents root-owned files in workspaces that later builds couldn't clean.

**Workspaces with a mounted socket.** A stage container started from the agent asks the *host's* engine to mount the workspace. The host doesn't know the agent's paths. The docker-workflow plugin solves this when Jenkins runs in a container: it detects the agent container and starts stage containers with `--volumes-from <agent>`, so the `agent_work` named volume appears at the same path. This is why the work directory must be a named volume and not a bind mount. T2 verifies it with a smoke build.

## 4. Configuration as code (AC-1 to AC-5, AC-7 to AC-10)

`casc.yaml` sections:

- **`jenkins`:**
  - `numExecutors: 0`;
  - `securityRealm.local` with `allowsSignup: false` and one user, `admin`, with password `${admin-password}`;
  - `authorizationStrategy.loggedInUsersCanDoAnything` with `allowAnonymousRead: false`;
  - `crumbIssuer.standard`;
  - `nodes`: a `permanent` agent named `docker-agent`, `remoteFS: /home/jenkins/agent`, label `docker`, `numExecutors: 2`, launched by `ssh` (host `agent`, credential `agent-ssh`, host key verification `nonVerifyingKeyVerificationStrategy`, because the agent is inside the compose network and recreated on every rebuild).
- **`credentials`:**
  - `basicSSHUserPrivateKey`, id `agent-ssh`, from `${agent-ssh-key}`;
  - `gitHubApp`, id `github-app`, with `appID: ${GITHUB_APP_ID}` and `privateKey: ${github-app-key.pem}` (PKCS#8; the runbook covers the conversion).
- **`unclassified`:**
  - `gitHubPluginConfig.hookSecretConfigs` → the credential `github-webhook-secret` (a `string` credential from `${webhook-secret}`). The GitHub plugin then checks `X-Hub-Signature-256` on every delivery and drops any that don't match (AC-7).
  - `lockableResourcesManager.declaredResources`: `e2e-stack` (AC-14).
  - `location.url` is set from `JENKINS_URL`, which is the local URL for now. The check run's link to the build uses it (AC-8).
- **`jobs`:** loads `jobs/senus.groovy` (job-dsl, §5), copied into the image at `/usr/share/jenkins/casc-jobs/`.

**From T4, `up` needs the GitHub App.** The controller mounts `github-app-key.pem` and `webhook-secret`, and its entrypoint exits with a message pointing to the runbook if `GITHUB_APP_ID` is empty or not numeric. Before T4, Jenkins started without them. The check is in the entrypoint, not a required compose variable (`${GITHUB_APP_ID:?}`), because Compose checks variables when it loads the project, so `down`, `down -v` and `logs` would fail too (found by `/code-review` on #30).

**Accepted risk: any `Jenkinsfile` can use the `github-app` credential.** It must be `GLOBAL` for the multibranch source to discover branches. A pipeline could bind it with `withCredentials`, mint an installation token (checks: write, contents: read) and post a `Jenkins` check run on **any commit in the repository**. Editing their own branch's `Jenkinsfile` already lets someone with push access turn their own check green. What the credential adds is a green check on **someone else's** commit, such as another PR's head, which would pass that PR through the required check once T9 applies the ruleset. Only branches and PRs from this repository are built (AC-10, no fork trait), so only people with push access can run a `Jenkinsfile`. Today that is the founder alone, so this is accepted, at the same trust boundary as ADR-0002's Docker-socket risk (a pipeline can already control the host's Docker engine). **Revisit before anyone else gets push access:** keep check publishing out of pipeline reach, for example with a folder-scoped credential that pipelines can't bind, or a separate App for discovery and for checks.

Secret values come from Docker secrets (`/run/secrets/<name>`). Non-secret IDs come from `.env`. `casc.yaml` contains only `${…}` references (AC-5).

**JCasC gotchas (found in T2):**
- **Every `${…}` is substituted, including inside job-dsl scripts.** An inline pipeline in `casc.yaml` must escape its own Groovy interpolation as `^${…}`, or JCasC silently replaces it with an empty string. The real `Jenkinsfile` is read from the repo, not from `casc.yaml`, so it isn't affected.
- **job-dsl doesn't delete jobs that are removed from `casc.yaml`.** They persist in `jenkins_home`.
- **JCasC runs before Jenkins loads jobs from disk (found in T4).** If `jenkins_home/jobs/` already exists at start-up, Jenkins lists it first, then drops any job it didn't load from it, including one JCasC has just created. The job is on disk but missing until the next restart. On an empty `jenkins_home` there is no `jobs/` folder and nothing is dropped. So job definitions live at `/usr/share/jenkins/casc-jobs/`, **never under `ref/`**: `jenkins.sh` copies `ref/` into `jenkins_home`, and a `ref/jobs/` would create the folder early. That is exactly what hid the job on T4's first boot.
- **Decided in T4: adding, removing or renaming a job needs `down -v`.** Both gotchas above are covered, and the rule is documented in `docker-compose.yml`, `casc.yaml`, `senus.groovy` and the GitHub App runbook §8, and T10 carries it into `ci.md`. A seed job with `removedJobAction: DELETE` was rejected: it adds a job, a build on every start, and job-dsl script security to manage, for a set of one job that rarely changes. AC-3's rebuild check already starts from `down -v`.

**Plugins (`plugins.txt`).** The set: configuration-as-code, job-dsl, workflow-aggregator, pipeline-model-definition, github, github-branch-source, github-checks, checks-api, docker-workflow, ssh-slaves, lockable-resources, junit, coverage, timestamper, ws-cleanup, credentials-binding.

They are resolved once with `jenkins-plugin-cli --plugins <names> --list` against the pinned LTS. Then **every** resolved plugin, dependencies included, is written into `plugins.txt` as `name:version`. `check-plugin-pins.sh` fails on any line without `:<version>`, or with `latest`. Updating plugins is a deliberate PR (NFR-2).

## 5. The multibranch job (AC-2, AC-8 to AC-10)

`jobs/senus.groovy` defines a `multibranchPipelineJob('senus')` with these settings:

- **Source:** `github` with `repoOwner: frederick2003`, `repository: Senus-PLC-Board-Report`, `credentialsId: github-app`, and a fixed source `id('senus-github')`, so a rebuild recreates the same source and doesn't re-key its branches (AC-3).
- **Traits:**
  - `gitHubBranchDiscovery(strategyId: 1)`: branches, excluding those that are also PRs;
  - `gitHubPullRequestDiscovery(strategyId: 2)`: the PR head revision, so the check run lands on the commit the developer pushed;
  - **no fork discovery trait,** so fork PRs are never discovered (AC-10);
  - `gitHubStatusChecks { name('Jenkins'); skip(false); unstableBuildNeutral(false); skipNotifications(true) }`, from github-checks, which publishes the single `Jenkins` check run (AC-8, decision 3). `skipNotifications(true)` turns off Branch Source's commit statuses, so there is no duplicate status and no statuses permission (decision 7). The planned separate `gitHubNotificationsSkip()` trait comes from a plugin we don't install, so it fails on the pinned set (found in T4).
- **Triggers:** `periodicFolderTrigger { interval('1h') }`, the backstop for missed webhooks (AC-9).
- **Orphaned items:** branch jobs for deleted branches and closed PRs are discarded after 7 days. Each branch keeps 20 builds, set by the `Jenkinsfile`'s `buildDiscarder` (the orphaned-item strategy counts branch jobs, not builds; corrected in T4).
- **Build strategy:** the default, so a build is triggered when a branch or PR is first discovered or changes.
- **Scan on start:** every controller start scans the repo, because job-dsl creating the job (clean `up`) or updating it (restart) starts a scan. A clean `up` then has a scanned job (AC-2), and commits pushed while Jenkins was down are built without a manual step (AC-9). A `queue('senus')` call doesn't work here: JCasC runs before Jenkins loads its build queue, which discards the entry (found in T4).

GitHub's `/github-webhook/` endpoint triggers an event-driven scan of just the affected branch or PR, so builds start within seconds of a push (AC-7).

**An orphaned `queued` check run per build (found in T4).** checks-api publishes a "queued" status when the build enters the queue, before the build exists. github-checks then creates a second `Jenkins` check run when the build starts, and that run is the one that goes in progress and then to the result. The first stays `queued`, linking to the job rather than the build. GitHub's latest-run view (the PR's checks list, `gh pr checks`) shows the real run. **Confirmed in T9:** the ruleset reads the latest run. PR #35's head had a `success` run plus an orphaned `queued` run and was `CLEAN`; a red latest run blocks (`BLOCKED`). On these plugin versions there is no setting that stops the queued status: `skipProgressUpdates` still sends it.

## 6. Pipeline (AC-11 to AC-16)

### 6.1 Jenkinsfile

```groovy
pipeline {
  agent none
  options {
    timestamps()
    timeout(time: 60, unit: 'MINUTES')   // whole build, including any wait for the e2e-stack lock
    disableConcurrentBuilds(abortPrevious: true)
    buildDiscarder(logRotator(numToKeepStr: '20'))
    // No skipDefaultCheckout(): each stage's dockerfile agent needs the checked-out
    // ci/images/<name>/Dockerfile in its workspace before it can build the stage image.
  }
  environment {                          // dependency caches on agent_work (T6, see below)
    UV_CACHE_DIR = '/home/jenkins/agent/caches/uv'
    npm_config_store_dir = '/home/jenkins/agent/caches/pnpm'
  }
  stages {
    stage('Prepare') {                   // reads the socket gid into dockerArgs (below)
      agent { label 'docker' }
      options { skipDefaultCheckout() }  // stage-level only: Prepare needs no source
      steps { script { /* dockerArgs = "… --group-add ${gid} …" */ } }
      post { cleanup { cleanWorkspace() } }
    }
    stage('Gates') {
      parallel {
        stage('Backend') {
          agent { dockerfile { dir 'ci/images/backend'; label 'docker'; args dockerArgs } }
          environment { TESTCONTAINERS_HOST_OVERRIDE = 'host.docker.internal' }
          steps {
            timeout(time: 15, unit: 'MINUTES') {   // execution only: starts after the executor is allocated
              sh 'bash ci/scripts/backend-check.sh'
            }
          }
          post {
            always {
              junit allowEmptyResults: true, skipPublishingChecks: true, testResults: 'backend/test-results/junit.xml'
              recordCoverage id: 'backend-coverage', name: 'Backend coverage',
                tools: [[parser: 'COBERTURA', pattern: 'backend/test-results/coverage.xml']],
                sourceCodeRetention: 'NEVER', enabledForFailure: true, failOnError: false, skipPublishingChecks: true
            }
            cleanup { cleanWorkspace() }   // cleanWs(deleteDirs: true, disableDeferredWipeout: true)
          }
        }
        stage('Frontend') { /* same shape, including the timeout inside steps and
                               post { always {…} cleanup { cleanWorkspace() } }:
                               ci/images/frontend, frontend-check.sh, 10 min,
                               frontend/test-results/junit.xml, frontend/coverage/cobertura-coverage.xml */ }
      }
    }
    stage('Images') {
      agent { dockerfile { dir 'ci/images/docker'; label 'docker'; args dockerArgs } }
      steps {
        timeout(time: 15, unit: 'MINUTES') {
          sh 'sh ci/scripts/build-images.sh'   // POSIX sh: docker:cli has no bash
        }
      }
      post { cleanup { cleanWorkspace() } }
    }
    stage('E2E') {
      agent { dockerfile { dir 'ci/images/e2e'; label 'docker'; args dockerArgs } }
      options { lock('e2e-stack') }        // waiting for the lock is bounded only by the 60-min build timeout
      environment {
        CI = 'true'; E2E_NETWORK_ATTACH = 'true'
        PLAYWRIGHT_BROWSERS_PATH = '/home/jenkins/agent/caches/ms-playwright'   // browser cache (T7)
      }
      steps {
        timeout(time: 15, unit: 'MINUTES') {  // starts once the lock is held and the container is up
          sh 'bash ci/scripts/e2e.sh'
        }
      }
      post {
        always  { script {
          try {       // JUnit first, so a failing teardown can't skip the report
            junit allowEmptyResults: true, skipPublishingChecks: true, testResults: 'frontend/test-results/junit/e2e.xml'
          } finally { // an abort or timeout skips e2e.sh's own trap (§6.4); bounded so it can't hold the lock
            timeout(time: 5, unit: 'MINUTES') { sh 'bash ci/scripts/e2e.sh teardown' }
          }
        } }
        unsuccessful { archiveArtifacts allowEmptyArchive: true, artifacts: 'frontend/playwright-report/**, frontend/test-results/artifacts/**' }
        cleanup { cleanWorkspace() }   // after archiveArtifacts, so artefacts are kept first
      }
    }
    // stage('Deploy') — CD stages on main arrive with the deploy work (out of scope).
  }
}
```

`dockerArgs` is a top-level Groovy variable, set by the Prepare stage:
`-v /var/run/docker.sock:/var/run/docker.sock --group-add <socket gid> --add-host=host.docker.internal:host-gateway`

- **Socket group ID:** the agent's entrypoint writes it to `/home/jenkins/agent/docker-gid`. A first `Prepare` stage on `label 'docker'` reads it once into a top-level Groovy variable, and later stages build their `args` from that variable. T2's smoke build proved this works (`--group-add 0`). On Docker Desktop the socket's group is 0, so `jenkins` and the stage containers join group `root`. This is within ADR-0002's accepted risk: anything that can reach the socket already controls the host's engine.
- **`--add-host`:** makes `host.docker.internal` resolve on a Linux host as well as on Docker Desktop. testcontainers' Postgres publishes on all interfaces, so the backend stage reaches it through the host gateway in both places (NFR-3).

The `Jenkinsfile` contains no gate logic. Every `steps` block runs one script inside its timeout (AC-11). Jenkins' default checkout runs at the start of each stage with an `agent`, so the source, including that stage's `ci/images/<name>/Dockerfile`, is in the workspace before the stage image is built. This is why the pipeline doesn't use `skipDefaultCheckout()`: with it, and with workspaces cleaned after every stage, a `dockerfile` agent would find no Dockerfile and the stage would fail before running anything. `main` runs the same pipeline (decision 4).

- **Workspace cleanup (AC-16).** Each stage with an `agent` gets its own workspace, and the parallel gates can't share one. So **every stage cleans its own workspace** in a `post { cleanup { cleanWs() } }` block. `cleanup` runs after `always` and `failure`, so reports are published and E2E artefacts archived before deletion. Because every build ends with an empty workspace, a stage that fails before writing its report can never publish a stale file from an earlier build, even with `allowEmptyResults: true` (AC-15).
- **Timeouts and queueing (AC-14, AC-16).** Stage `options` wrap agent allocation. A stage-level timeout would therefore also count time spent waiting: for one of the agent's 2 executors, which another branch's build may hold, and for E2E, for the `e2e-stack` lock. A stage could then time out before its script even starts. So **every stage puts its execution timeout inside `steps`**: Backend 15, Frontend 10, Images 15 and E2E 15 minutes. E2E takes the lock in `options`. All waiting, for an executor or for the lock, is bounded by the build's overall timeout, raised to 60 minutes so a build can queue behind one or two others and still finish.
- **A timeout reads as a failure on GitHub (found in T6).** When a stage's timeout fires, Jenkins records the build as `ABORTED`, not `FAILURE`, because that is what the `timeout` step does. The `Jenkins` check run still concludes `failure`, titled `Gates/Backend: error in 'sh' step` with the summary `Timeout has been exceeded`. So the check names the stage (AC-16), and a required check blocks the merge. No conversion to `FAILURE` is needed.
- **Reports publish no check runs of their own (T6).** With github-checks installed, `junit` and `recordCoverage` each publish an extra check run by default (`Tests`, `Backend coverage`, …). Both set `skipPublishingChecks: true`, which keeps the single `Jenkins` check (decision 3). `recordCoverage` also sets `enabledForFailure: true`, or it would skip a failed stage's coverage (AC-15), and `sourceCodeRetention: 'NEVER'`, so it doesn't copy the sources into the build. The design's earlier `skipNoSourceCode` isn't an option on the pinned plugin.
- **No-report noise after an early failure.** A stage that fails before its runner writes anything logs `No test report files were found` (junit, from `allowEmptyResults`) and `[Coverage] [-ERROR-] No files found …` (`failOnError: false`). Neither step fails or changes the result. These lines are expected, and `ci.md` (T10) says so.
- **Dependency caches (T6).** The top-level `environment` puts the uv cache and the pnpm store under `/home/jenkins/agent/caches/`, on the `agent_work` volume. `--volumes-from` shares that volume with every stage container, and `cleanWs()` doesn't touch it, so warm builds skip the downloads. The pnpm store is on the same filesystem as the workspaces, so installs hardlink. The caches grow over time; pruning them is in `ci.md` (T10).
- **`cleanWs(deleteDirs: true, disableDeferredWipeout: true)`.** The default deferred wipeout renames the workspace and deletes it in the background, so a listing straight after the build wouldn't be empty. Each workspace directory, and its `@tmp` sibling, stays behind empty; Jenkins recreates them on the next build.

### 6.2 Stage images (AC-11, NFR-2)

These are built through `agent { dockerfile }`, so the host's layer cache makes them close to free after the first build. Each `FROM` is pinned to the same tags as spec 001:

- **`backend`:** `python:3.12.16-slim-trixie`, plus `uv` copied from `ghcr.io/astral-sh/uv:0.13.7`.
- **`frontend`:** `node:24.22.3-trixie-slim`, with `corepack enable`. pnpm comes from `packageManager`.
- **`e2e`:** `node:24.22.3-trixie-slim` with pnpm 10.10.0, the same Docker CLI, buildx and compose packages as the agent image, and Chromium's system libraries from `npm exec playwright@1.65.1 -- install-deps chromium`, baked in. `PLAYWRIGHT_VERSION` must match `@playwright/test` in `frontend/package.json`. The browser binary itself is still installed by `e2e.sh` on each run, into `PLAYWRIGHT_BROWSERS_PATH` on the `agent_work` volume. A fresh agent downloads it once (about 1 min 45 s, 700 MB in the cache) with no extra step, and later runs reuse it (AC-14, T7).
- **pnpm is activated, not only prepared (found in T7).** Without `--activate`, corepack's default stays its own last-known-good pnpm (12.x), and the image's `pnpm --version` check downloaded that too. Inside `frontend/` the pinned version still wins, which is why T6 passed. Both Node images now run `corepack prepare "pnpm@${PNPM_VERSION}" --activate`, and the build fails unless `pnpm --version` equals `PNPM_VERSION`.
- **`docker`:** `docker:28.4.0-cli`, matching the host engine, with `ENTRYPOINT []`. With the image's own `docker-entrypoint.sh`, docker-workflow's `docker top` check that `cat` is running raced the entrypoint and logged a false `ERROR: The container started but didn't run the expected command`, although the stage ran fine (found in T6). It has no bash, so `build-images.sh` is POSIX `sh`.

**Stage containers run as uid 1000 (found in T6).** docker-workflow starts every stage container as the agent's user, which has no passwd entry in these images, so each image sets `HOME=/tmp`. The frontend image prepares pnpm at build time into a world-readable `COREPACK_HOME=/opt/corepack`, because corepack can't download it at run time as uid 1000. Its `PNPM_VERSION` build argument must match `packageManager` in `frontend/package.json`, or the gate fails at its first pnpm call. The backend image sets `UV_PYTHON_DOWNLOADS=never`, so uv uses the image's Python 3.12.16. uv keeps its default hardlink mode, because the cache and the venv are both on the `agent_work` volume.

### 6.3 E2E networking (AC-14)

**The problem.** The app's compose file publishes ports on the host's `127.0.0.1`. Inside the E2E stage container, `127.0.0.1` is the container itself, so Playwright can't reach the published port. On a Linux host, `host.docker.internal` (the gateway) can't reach ports bound only to the host's loopback either.

**The design.** `e2e.sh` gains an optional CI mode, switched on by `E2E_NETWORK_ATTACH=true`. It takes the ID of the container it is running in from `$HOSTNAME`, read **inside** the stage container, where Docker sets it to the container ID. The pipeline's `env.HOSTNAME` can't be used: it is evaluated in the pipeline context and may be the agent's hostname, or missing. Before anything starts, it checks with `docker inspect` that `$HOSTNAME` is a container on the engine. After `up -d --build --wait`, it runs:

1. `docker network connect senus-e2e_default "$HOSTNAME"`. The stage container joins the app stack's network.
2. `export PLAYWRIGHT_BASE_URL=http://web:3000`. Playwright reaches `web` by its service name, with no host ports involved.
3. The existing `cleanup` trap first runs `docker network disconnect` (only if the network still exists), then `down -v`.

**A separate project, with no host ports (changed in T7).** Jenkins shares the host's Docker engine, so a CI run with the fixed project name `senus` would `down -v` a developer's local stack and delete its database. In CI mode, `e2e.sh` therefore runs compose as `docker compose -p senus-e2e -f docker-compose.yml -f ci/e2e/compose.ci.yml`. The override removes every service's host ports with Compose's `ports: !reset []`, so the CI stack also can't collide with a local stack on 3000/8000/5432. The files are passed with `-f`, not `COMPOSE_FILE`, because that variable's separator is `;` on Windows and `:` on Linux. The `check-yaml` pre-commit hook rejects the `!reset` tag, so that one file is checked for syntax only (`--unsafe`).

Local runs, where the variable is unset, behave exactly as before: project `senus`, published ports, Playwright on `127.0.0.1`.

**Spike result (T7): network attach works; no fallback needed.** On Docker Desktop 28.4, a container started the way docker-workflow starts stage containers (`-u 1000:1000`, the socket mounted, `--group-add 0`) found its own ID as `$HOSTNAME` (it matched `docker ps --no-trunc`), attached itself to `senus-e2e_default`, fetched `http://web:3000` (the page title) and `http://api:8000/health`, and detached. In Jenkins, every E2E stage logged the container ID it attached.

### 6.4 Concurrency (AC-14, decision 6)

The agent has 2 executors, so one build's two gate stages run at the same time. `disableConcurrentBuilds(abortPrevious: true)` keeps each branch to one build at a time: a newer push aborts the older build. Across branches, only one build can hold `lock('e2e-stack')`, so E2E compose stacks never overlap. JCasC declares the resource (§4). The lock is taken before the stage's agent is allocated, so a waiting build holds no executor, and its 15-minute timeout starts only after it has the lock. The lock is held only for the E2E stage, so other builds' gates and image builds carry on meanwhile.

**An aborted build doesn't run `e2e.sh`'s trap (found in T7).** The design assumed the trap tears the stack down on abort. It doesn't. An abort, or a timeout inside `steps`, kills the `docker exec`'d shell, and docker-workflow then stops the stage container, so bash never gets to run its EXIT trap. In T7 this left the `senus-e2e` containers, volume and network behind. The E2E stage's `post { always }` therefore runs `bash ci/scripts/e2e.sh teardown`, which only disconnects and runs `down -v`. It runs inside the still-live stage container, before the lock is released. After a normal run there is nothing left, and it is a no-op of about 3 s. It runs after JUnit is published, with its own 5-minute timeout, so it can neither hide the report nor hold the lock for long. If the controller or agent dies, `post` never runs, so every CI run also removes any leftover `senus-e2e` stack before its own `up`. If the dead build's stage container is still running and attached, it would keep the network alive through every later `down`. So the pre-clean force-disconnects anything still attached (under the lock, only stale stage containers can be) and removes the network. It never stops those containers. In CI mode, `down` adds `--rmi local`, so the stack's built images don't pile up on the shared engine; the build cache is kept. `e2e.sh teardown` refuses to run outside CI mode, because locally it would delete the `senus` stack's database.

## 7. Reports (AC-15)

Reports are written locally as well as in CI, so the gate scripts stay the single source of truth:

- **Backend.** `pytest-cov` is added to the dev group. `backend-check.sh`'s test step becomes `uv run pytest --junitxml=test-results/junit.xml --cov=app --cov-report=xml:test-results/coverage.xml --cov-report=term`. `test-results/` is git-ignored.
- **Frontend.** `@vitest/coverage-v8` is added. `vitest.config.mts` sets `reporters: ['default', 'junit']` with `outputFile.junit: 'test-results/junit.xml'`, and `coverage: { provider: 'v8', reporter: ['text', 'cobertura'], reportsDirectory: 'coverage' }`. `pnpm test` runs with `--coverage`.
- **E2E.** Already writes `frontend/test-results/junit/e2e.xml`, plus the HTML report and traces.

Publishing (§6.1) uses `allowEmptyResults: true` and `failOnError: false`, so a stage that fails before its runner writes anything, or is skipped, doesn't make publishing fail (AC-15). Coverage is published through the Coverage plugin with **no quality gates** (reported, not enforced).

## 8. Merge gate (AC-17, AC-18)

- **Pre-publication audit (T8):**
  - `gitleaks git --log-opts=--all` over the full history;
  - `git log --all --diff-filter=A --name-only | grep -iE '\.(pdf|docx?)$'` must return nothing;
  - `Project-Context.md`, `Project-Requirements.md` and `.claude/` must never appear in history;
  - the founder reviews the report and changes the visibility.
- **`ci/github/ruleset.json`:**
  - `target: branch`, `enforcement: active`;
  - `conditions.ref_name.include: ["refs/heads/dev", "refs/heads/main"]`;
  - `rules`:
    - `required_status_checks`: `[{ "context": "Jenkins", "integration_id": 5912287 }]`, `strict_required_status_checks_policy: false`;
    - added in T9: `deletion`, `non_fast_forward`, and `pull_request` with 0 required approvals;
  - `bypass_actors: [{ "actor_type": "RepositoryRole", "actor_id": 5, "bypass_mode": "pull_request" }]`, where 5 is the built-in admin role.

  The `Jenkins` context must match the check name from §5 exactly.
  - **Pinned to the GitHub App (changed in T9).** `integration_id` is the App's ID (`senus-ci-frederick2003`, 5912287), so only Jenkins's App can satisfy the check, not a commit status or another app with the same name. The design deferred this, because the ID differs per installation. With the repo public and the ruleset live, `/code-review` flagged the name-only match as spoofable, and the founder chose to pin it. The ID isn't secret: GitHub shows it on every check run. **If the App is ever recreated, update `integration_id` and re-apply.**
  - **PRs only, no deletion, no force-push (added in T9, founder decision).** Without these rules, `dev` and `main` could be deleted, force-pushed, or pushed to directly with any green commit, skipping the PR, CodeRabbit and the Linear link that CLAUDE.md §9 requires. The `pull_request` rule needs 0 approvals (there is one developer). The file also spells out GitHub's stored defaults (`required_reviewers: []`, `require_extra_approval_for_unattributed_changes: true`), so the comparison matches; with 0 required approvals that setting blocked nothing (#35 was `CLEAN`).
  - **`strict_required_status_checks_policy: false`, kept deliberately.** Strict mode makes every PR re-merge `dev` and re-run the whole pipeline before merging whenever `dev` moves. On a single local agent that serialises all merges behind 3-minute builds. Two PRs that are each green but conflict in behaviour are caught by the post-merge build on `dev`, and ADR-0007's freeze-and-fix procedure covers a red `dev`. Revisit when there is more than one developer.
- **`apply-ruleset.sh`:** finds an existing ruleset by name with `gh api`, then creates or updates it. It is run only after the founder confirms, because it changes the live repo.
  - **As built (T9):** the ruleset is named `Require Jenkins check`. The file spells out GitHub's defaults (`exclude: []`, `do_not_enforce_on_create: false`), so the stored ruleset compares equal to it.
  - **Idempotent by comparison, not by blind `PUT`.** The script reads the live ruleset's `{name, target, enforcement, conditions, rules, bypass_actors}` and sends nothing when they equal the file. After a create or update it reads them back, and fails if GitHub stored something different.
  - **`--dry-run`** reports what would change and sends nothing. It exits **3** when the ruleset is missing or differs (0 when up to date), so a scheduled check can detect drift.
  - **The comparison ignores array order** (`walk` sorts every array on both sides), because GitHub reorders lists (it stored `rules` in a different order from the file).
  - **Admins only.** GitHub returns `bypass_actors` only to admins, so the script checks `permissions.admin` first and stops with a clear message for anyone else. It reads the ruleset's name with gh's jq, not `sed`, so reformatting the file doesn't break it.
  - **No `jq` dependency** (the Windows host has none): the comparison runs in `gh`'s built-in jq, with the file's JSON pasted in as a jq literal.
- **`docs/runbooks/ci.md`:**
  - how to start, stop and update Jenkins;
  - how to read a failed check;
  - the recovery steps (rescan, redelivery, Build Now; AC-9);
  - the **CI bypass** procedure (ADR-0002) with the **ADR-0007** recovery path;
  - pruning Docker disk usage (`docker builder prune`, `docker image prune`).
- **`.github/pull_request_template.md`:** Linear issue, spec and ACs, evidence, plus an optional "CI bypass" section with the required fields.

## 9. Error cases

| Case | Behaviour |
| --- | --- |
| Jenkins down while pushing | No build. The PR's `Jenkins` check stays "Expected", so the ruleset blocks the merge. The hourly scan builds the commit once Jenkins is up (AC-9). |
| smee relay down or channel lost | The same as above. To recover, start `smee` again, redeliver from the App's *Recent deliveries*, or rescan. |
| Forged or altered webhook | The signature doesn't match, the GitHub plugin drops it, and nothing builds (AC-7). |
| Build ran but no check posted | Build Now on the branch job re-publishes it (AC-9, ADR-0002). |
| Docker Desktop not running | The agent goes offline and builds queue. `ci.md` says to start Docker Desktop. The queued builds then run. |
| Disk fills with images | `docker system df` and the prune steps are in `ci.md`. The stage images are small and shared. |
| Agent recreated | The SSH key comes from `secrets/`, so the controller reconnects automatically. Workspaces are disposable. |

## 10. Test plan

| AC | Verification (recorded in `tasks.md`, then in `requirements.md` §Verification) |
| --- | --- |
| AC-1 | File review; `check-plugin-pins.sh` passes, and fails on an unpinned line in a scratch copy |
| AC-2 | Clean `up -d --build --wait`: three healthy services, the job exists and has scanned |
| AC-3 | JCasC export diff before and after `down -v` / `up` |
| AC-4 | JCasC review; anonymous `curl /api/json` → 401/403; a build log shows `Running on docker-agent` |
| AC-5 | `pre-commit run gitleaks --all-files`; `casc.yaml` review |
| AC-6 | The founder follows the runbook once |
| AC-7 | Push to build start ≤ 60 s (timestamps); forged `curl` delivery → rejected, no build |
| AC-8 | A real PR shows the `Jenkins` check: pending, then success or failure |
| AC-9 | The four recovery cases on the pinned plugins (T11) |
| AC-10 | Job config review (no fork trait) |
| AC-11 | `Jenkinsfile` review |
| AC-12 | Test counts in the build log match a local run at the same SHA |
| AC-13 | Build log: both `runtime` images built |
| AC-14 | Two PR builds triggered together, both green; the second's E2E waits on `e2e-stack`; nothing left in `docker ps -a` / `docker volume ls` |
| AC-15 | A green build shows three JUnit results and two coverage reports; a failing-test PR; a forced pre-pytest timeout |
| AC-16 | The five separate checks listed in the AC |
| AC-17 | Audit report; `gh api …/rulesets`; a red-check PR can't merge without the bypass |
| AC-18, AC-19 | Review; follow the README CI section on a clean checkout |
| AC-20 | A real PR into `dev`, with warm and cold durations recorded |

## 11. Risks and decisions

- **DooD workspace mounting** depends on docker-workflow's container detection (§3). T2's smoke build proves it before any pipeline work. If it fails, the fallback is to give the agent the same absolute workspace path on the host engine, as a named volume mounted at an identical path.
- **E2E networking** is spiked first in T7 (§6.3).
- **GitHub App private key format.** Jenkins needs PKCS#8. GitHub issues PKCS#1, so the runbook includes the `openssl pkcs8 -topk8 -nocrypt` step.
- **Cold-build time.** The first image and stage builds are slow, about 6 minutes for `pnpm install`, as in spec 001. AC-20 records the cold time but doesn't enforce it. A registry cache comes with spec 003.
- **Sprint capacity.** There are 12 tasks, about Sprint 0's whole throughput. This is reviewed mid-sprint (Thu 26 Nov). T9–T11 are the first to move to Sprint 2.
