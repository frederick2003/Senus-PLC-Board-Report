# Sprint 0: Foundations

| | |
| --- | --- |
| **Dates** | Mon 16 Nov – Sun 22 Nov 2026 |
| **Goal** | Anyone can clone the repo, run one command, and get a working (empty) stack. Every push is checked by Jenkins. Every open architectural decision is recorded. |
| **Branch** | `feat/001-dev-environment`, `feat/002-jenkins-ci`, `chore/sprint-0-docs` → `dev` |

## Committed

| ID | Item | Type | Spec | Status |
| --- | --- | --- | --- | --- |
| 001 | Dev environment and app scaffold (backend, frontend, Postgres+pgvector, docker compose, test harnesses, pre-commit) | Spec | `specs/001-dev-environment/` | Requirements approved; design + tasks drafted |
| 002 | Jenkins CI pipeline (JCasC controller, Docker agents, multibranch + GitHub status checks, parallel quality gates) | Spec | `specs/002-jenkins-ci/` | Not started |
| ADR-0001 | Record architecture decisions (adopt ADRs) | ADR | `docs/adr/` | Not started |
| ADR-0002 | CI/CD on Jenkins: hosting (EC2 + instance role), agents, pipeline-as-code | ADR | `docs/adr/` | Not started |
| ADR-0003 | IaC tool: Terraform vs AWS CDK | ADR | `docs/adr/` | Not started |
| ADR-0004 | Auth: Amazon Cognito vs app-managed JWT | ADR | `docs/adr/` | Not started |
| ADR-0005 | Background jobs: SQS + worker vs in-process task runner | ADR | `docs/adr/` | Not started |
| ADR-0006 | Embedding model and vector store (Bedrock embeddings + pgvector) | ADR | `docs/adr/` | Not started |
| C-1 | Document catalogue: `data-catalog.yaml` (file, SHA-256, doc type, entity, period, version/status) for all 20 source files | Chore | n/a | Not started |
| C-2 | Docs skeletons: `docs/assumptions.md`, `docs/validation.md`, `docs/ai-workflow.md`, `docs/metrics.md` | Chore | n/a | Not started |
| C-3 | Decide whether `*/CLAUDE.md` files are committed | Decision | n/a | Done: committed (un-ignored 15 Nov) |

## Stretch

| ID | Item | Notes |
| --- | --- | --- |
| 003 | AWS foundation: IaC skeleton (state backend, ECR repos, S3 docs bucket, Jenkins EC2 + IAM role) | Depends on ADR-0003. Moves to Sprint 1 if not started by Thu. |

## Out of scope this sprint

Domain data model, extraction, metrics, auth implementation, any production deploy.

## Risks

| Risk | Mitigation |
| --- | --- |
| Jenkins on a local Windows host can't receive GitHub webhooks | Run a local Jenkins for pipeline development and trigger it manually or by polling. Use webhooks once Jenkins is on EC2 (spec 003). |
| Docker-in-Docker for Jenkins agents (testcontainers and compose inside CI) | Mount the host Docker socket for the agent. Document the trade-off in ADR-0002. |
| Bedrock model access must be requested per model or region | Request Claude and embedding model access on day 1, even though they're first used in Sprint 2. |
| AWS spend | Set a billing alarm on day 1, and stop the Jenkins EC2 instance when idle. |

## Daily log

- **Mon 16 Nov:**
- **Tue 17 Nov:**
- **Wed 18 Nov:**
- **Thu 19 Nov:**
- **Fri 20 Nov:**

## Sprint review

_What was demoed, which ACs were met, and evidence links._

## Retro

- **Keep:**
- **Change:**
- **Try:**
