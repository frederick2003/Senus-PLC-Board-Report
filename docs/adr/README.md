# Architecture decision records

Significant architectural decisions are recorded here, one per file, in Michael Nygard's format. Why we do this and the rules are in [ADR-0001](0001-record-architecture-decisions.md). In short:

- **When:** the decision is costly to reverse, constrains more than one spec, or an assessor would ask "why this?". A choice local to one spec stays in its `design.md`.
- **How:**
  1. Copy [`template.md`](template.md) to `NNNN-kebab-case-title.md`, using the next number.
  2. Open a PR into `dev` with the Linear issue ID in the title.
  3. The ADR is **Proposed** while in review and set to **Accepted** before merge.
  4. Add it to the index below in the same PR.
- **Changing a decision:** never edit an accepted ADR's decision. Write a new ADR that supersedes it, and set the old one's status to "Superseded by ADR-NNNN", or "Superseded in part by ADR-NNNN" when only some clauses change ([ADR-0008](0008-allow-an-adr-to-be-superseded-in-part.md)).
- **Statuses:** Proposed, Accepted, Deprecated, Superseded by ADR-NNNN, and Superseded in part by ADR-NNNN (added by ADR-0008).

## Index

| ADR | Title | Status | Linear |
| --- | --- | --- | --- |
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Superseded in part by ADR-0008 | SEN-18 |
| [0002](0002-ci-cd-on-jenkins.md) | CI/CD on Jenkins, configured as code, local first and then on EC2 | Superseded in part by ADR-0007, ADR-0009 | SEN-19 |
| [0003](0003-iac-with-terraform.md) | Provision AWS with Terraform | Accepted | SEN-22 |
| [0004](0004-app-managed-jwt-auth.md) | Authenticate with app-managed JWTs in an httpOnly cookie, with seeded accounts | Accepted | SEN-23 |
| [0005](0005-in-process-extraction-runner.md) | Run extraction in-process in the API, tracked in Postgres | Accepted | SEN-24 |
| 0006 | Embedding model and vector store | Withdrawn 9 Dec 2026: the new brief has no Q&A or retrieval (SEN-58) | SEN-25 |
| [0007](0007-recovery-from-a-red-post-bypass-build.md) | Recover from a red post-bypass build with a fix PR that has a green check | Accepted | SEN-29 |
| [0008](0008-allow-an-adr-to-be-superseded-in-part.md) | Allow an ADR to be superseded in part | Accepted | SEN-41 |
| [0009](0009-host-on-one-ec2-instance-with-compose.md) | Host prod on one EC2 instance running the compose stack; Jenkins stays local | Superseded in part by ADR-0011 | SEN-46 |
| [0010](0010-llm-provider-anthropic-api.md) | Call Claude through the Anthropic API | Accepted | SEN-47 |
| [0011](0011-restore-points-by-schema-revision-and-immutable-release-files.md) | Key restore points by schema revision, and keep release files immutable per SHA | Accepted | SEN-46 |
| [0012](0012-agent-orchestration-with-human-gates.md) | Orchestrate the plan as gated stages of hand-written tool-use agents, with numbers computed by deterministic engines | Proposed | SEN-58 |
