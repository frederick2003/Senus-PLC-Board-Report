// The multibranch job for this repo (spec 002 design §5). casc.yaml loads this file through
// JCasC's `jobs:` on every controller start.
//
// JCasC substitutes every dollar-brace variable it finds, in this file too, so this file must
// not contain any (design §4).
//
// The job scans on every controller start without a queue() call: job-dsl creating it (clean
// `up`, AC-2) or updating it (restart) starts a scan, so commits pushed while Jenkins was down
// are built (AC-9). A queue() call here would be lost: JCasC runs before the queue is loaded.
//
// Adding, removing or renaming a job needs
// `docker compose -f ci/jenkins/docker-compose.yml down -v` (design §4, decided in T4): job-dsl
// never deletes a removed job, and a job added to an existing jenkins_home is dropped at start-up
// because JCasC creates it before Jenkins loads jobs from disk.

multibranchPipelineJob('senus') {
    displayName('Senus PLC Board Report')
    description('Branches and PRs of frederick2003/Senus-PLC-Board-Report. Configured as code in ci/jenkins/controller/jobs/senus.groovy.')

    branchSources {
        branchSource {
            source {
                github {
                    // A fixed ID, so a rebuild recreates the same source and doesn't re-key
                    // its branches (AC-3).
                    id('senus-github')
                    repoOwner('frederick2003')
                    repository('Senus-PLC-Board-Report')
                    repositoryUrl('https://github.com/frederick2003/Senus-PLC-Board-Report')
                    configuredByUrl(true)
                    credentialsId('github-app')
                    traits {
                        // Branches, excluding those that are also filed as PRs.
                        gitHubBranchDiscovery { strategyId(1) }
                        // The PR head revision, so the check run lands on the pushed commit.
                        gitHubPullRequestDiscovery { strategyId(2) }
                        // No fork PR discovery trait: fork PRs are never built (AC-10).
                        // One check run named `Jenkins` (AC-8, decision 3). skipNotifications
                        // turns off Branch Source's commit statuses, so the check run is the only
                        // report and the App needs no statuses permission (decision 7).
                        gitHubStatusChecks {
                            name('Jenkins')
                            skip(false)
                            unstableBuildNeutral(false)
                            skipNotifications(true)
                        }
                    }
                }
            }
        }
    }

    // Backstop for missed webhooks (AC-9).
    triggers {
        periodicFolderTrigger { interval('1h') }
    }

    // Branch jobs for deleted branches and closed PRs are discarded after 7 days. How many
    // builds each branch keeps is set by the Jenkinsfile's buildDiscarder.
    orphanedItemStrategy {
        discardOldItems { daysToKeep(7) }
    }

    factory {
        workflowBranchProjectFactory { scriptPath('Jenkinsfile') }
    }
}
