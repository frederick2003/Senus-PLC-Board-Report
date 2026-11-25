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
| [0002](0002-ci-cd-on-jenkins.md) | CI/CD on Jenkins, configured as code, local first and then on EC2 | Superseded in part by ADR-0007 | SEN-19 |
| 0003 | IaC tool: Terraform vs AWS CDK | Not written | SEN-22 |
| 0004 | Auth: Amazon Cognito vs app-managed JWT | Not written | SEN-23 |
| 0005 | Background jobs: SQS + worker vs in-process | Not written | SEN-24 |
| 0006 | Embedding model and vector store | Not written | SEN-25 |
| [0007](0007-recovery-from-a-red-post-bypass-build.md) | Recover from a red post-bypass build with a fix PR that has a green check | Proposed | SEN-29 |
| [0008](0008-allow-an-adr-to-be-superseded-in-part.md) | Allow an ADR to be superseded in part | Proposed | SEN-41 |
