// CI pipeline (spec 002 design §6.1). Each stage runs one ci/scripts/*.sh script in a pinned
// stage image (AC-11), so every step can also be run locally from the README. No gate logic
// lives here: only where each script runs, its timeout and the reports it leaves behind.
//
// Every stage with an agent builds its stage image from ci/images/<name>/Dockerfile in its own
// checked-out workspace, so there is no top-level skipDefaultCheckout() (design §6.1).
// Timeouts sit inside `steps`, so time spent waiting for an executor isn't counted; the
// 60-minute build timeout bounds all waiting (AC-16).

// Set by the Prepare stage, from the socket group ID the agent's entrypoint writes (design §6.1).
// Prepare and the stages that use it may land on different `docker` agents, so every agent with
// that label must share the host's socket group. Today there is one agent per host (design §3).
def dockerArgs = ''

// cleanWs() without deferred wipeout deletes the workspace before the stage ends, instead of
// renaming it and deleting it in the background, so the workspace is empty when the build is.
def cleanWorkspace() {
    cleanWs(deleteDirs: true, disableDeferredWipeout: true)
}

pipeline {
    agent none
    options {
        timestamps()
        timeout(time: 60, unit: 'MINUTES')
        // On every branch, as AC-14 asks. Revisit for main when CD stages arrive: a newer merge
        // must not abort a deploy halfway through.
        disableConcurrentBuilds(abortPrevious: true)
        buildDiscarder(logRotator(numToKeepStr: '20'))
    }
    environment {
        // Dependency caches on the agent_work volume, which docker-workflow shares with every
        // stage container (--volumes-from) and cleanWs() doesn't touch, so warm builds reuse
        // them. The pnpm store is on the workspace's filesystem, so installs can hardlink.
        UV_CACHE_DIR = '/home/jenkins/agent/caches/uv'
        npm_config_store_dir = '/home/jenkins/agent/caches/pnpm'
    }
    stages {
        stage('Prepare') {
            agent { label 'docker' }
            options { skipDefaultCheckout() }
            steps {
                script {
                    // `|| true`, so a missing file reaches the error below instead of a bare cat failure.
                    String gid = sh(returnStdout: true,
                        script: 'cat /home/jenkins/agent/docker-gid 2>/dev/null || true').trim()
                    if (!(gid ==~ /\d+/)) {
                        error("docker-gid is '${gid}', not a group ID: is the agent's entrypoint running?")
                    }
                    dockerArgs = "-v /var/run/docker.sock:/var/run/docker.sock --group-add ${gid} " +
                        '--add-host=host.docker.internal:host-gateway'
                }
            }
            post { cleanup { cleanWorkspace() } }
        }
        stage('Gates') {
            parallel {
                stage('Backend') {
                    agent { dockerfile { dir 'ci/images/backend'; label 'docker'; args dockerArgs } }
                    environment {
                        // testcontainers' Postgres publishes on the host; reach it through the
                        // host gateway, as --add-host maps it on Linux and Docker Desktop alike.
                        TESTCONTAINERS_HOST_OVERRIDE = 'host.docker.internal'
                    }
                    steps {
                        timeout(time: 15, unit: 'MINUTES') {
                            sh 'bash ci/scripts/backend-check.sh'
                        }
                    }
                    post {
                        always {
                            junit allowEmptyResults: true, skipPublishingChecks: true,
                                testResults: 'backend/test-results/junit.xml'
                            recordCoverage id: 'backend-coverage', name: 'Backend coverage',
                                tools: [[parser: 'COBERTURA', pattern: 'backend/test-results/coverage.xml']],
                                sourceCodeRetention: 'NEVER', enabledForFailure: true,
                                failOnError: false, skipPublishingChecks: true
                        }
                        cleanup { cleanWorkspace() }
                    }
                }
                stage('Frontend') {
                    agent { dockerfile { dir 'ci/images/frontend'; label 'docker'; args dockerArgs } }
                    // Only this stage: vitest.config.mts reads CI for its CI time budget and worker
                    // cap (SEN-44). Setting it for the whole pipeline would also turn on Playwright's
                    // retries in E2E, which could hide flaky tests there.
                    environment { CI = 'true' }
                    steps {
                        timeout(time: 10, unit: 'MINUTES') {
                            sh 'bash ci/scripts/frontend-check.sh'
                        }
                    }
                    post {
                        always {
                            junit allowEmptyResults: true, skipPublishingChecks: true,
                                testResults: 'frontend/test-results/junit.xml'
                            recordCoverage id: 'frontend-coverage', name: 'Frontend coverage',
                                tools: [[parser: 'COBERTURA', pattern: 'frontend/coverage/cobertura-coverage.xml']],
                                sourceCodeRetention: 'NEVER', enabledForFailure: true,
                                failOnError: false, skipPublishingChecks: true
                        }
                        cleanup { cleanWorkspace() }
                    }
                }
            }
        }
        stage('Images') {
            agent { dockerfile { dir 'ci/images/docker'; label 'docker'; args dockerArgs } }
            steps {
                timeout(time: 15, unit: 'MINUTES') {
                    sh 'sh ci/scripts/build-images.sh'
                }
            }
            post { cleanup { cleanWorkspace() } }
        }
        stage('E2E') {
            agent { dockerfile { dir 'ci/images/e2e'; label 'docker'; args dockerArgs } }
            // One compose stack at a time across all builds (AC-14). Waiting for the lock is
            // bounded only by the 60-minute build timeout, not by the stage's own timeout.
            options { lock('e2e-stack') }
            environment {
                CI = 'true'
                // e2e.sh's CI mode: project senus-e2e, no host ports, network attach (design §6.3).
                E2E_NETWORK_ATTACH = 'true'
                // Chromium is installed by e2e.sh on each run, into a cache on agent_work.
                PLAYWRIGHT_BROWSERS_PATH = '/home/jenkins/agent/caches/ms-playwright'
            }
            steps {
                timeout(time: 15, unit: 'MINUTES') {
                    sh 'bash ci/scripts/e2e.sh'
                }
            }
            post {
                always {
                    script {
                        try {
                            // JUnit first, so a failing teardown can't skip the test report.
                            junit allowEmptyResults: true, skipPublishingChecks: true,
                                testResults: 'frontend/test-results/junit/e2e.xml'
                        } finally {
                            // An abort or timeout kills e2e.sh before its own trap tears the stack
                            // down, so tear it down again here, inside the stage and under the
                            // lock, even if publishing threw. After a normal run it is a no-op.
                            // Its own timeout, so a hung teardown can't hold the lock for long.
                            timeout(time: 5, unit: 'MINUTES') {
                                sh 'bash ci/scripts/e2e.sh teardown'
                            }
                        }
                    }
                }
                unsuccessful {
                    archiveArtifacts allowEmptyArchive: true,
                        artifacts: 'frontend/playwright-report/**, frontend/test-results/artifacts/**'
                }
                // `unsuccessful` covers FAILURE and ABORTED (a timeout aborts). `cleanup` runs
                // after it, so the artefacts are archived before the workspace goes.
                cleanup { cleanWorkspace() }
            }
        }
        // CD stages on main arrive with the deploy work (out of scope for spec 002).
    }
}
