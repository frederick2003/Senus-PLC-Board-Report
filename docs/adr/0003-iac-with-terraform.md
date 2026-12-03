# ADR-0003: Provision AWS with Terraform

| | |
| --- | --- |
| **Status** | Accepted (3 Dec 2026) |
| **Date** | 3 Dec 2026 |
| **Deciders** | Founder (with Claude Code drafting) |
| **Linear** | SEN-22 |

## Context

The app must be deployed on AWS (CLAUDE.md §1). CLAUDE.md §6 reserves `infra/` for infrastructure as code, and §12 says every infrastructure change needs explicit confirmation. On 3 Dec the founder set a 21 Dec deadline and chose a small footprint: one EC2 instance running the compose stack (ADR-0009). So the IaC only has to describe about ten resources:

- an EC2 instance and an Elastic IP;
- a security group;
- an IAM instance role;
- an S3 bucket;
- two ECR repositories;
- SSM parameters;
- a billing alarm.

Spec 003 needs the tool chosen before it can be written. The tool must be quick to learn and review. Assessors read the code, so a reviewed plan should be easy to show.

## Options considered

| Option | For | Against |
| --- | --- | --- |
| **Terraform (chosen)** | Declarative HCL that reads like the resource list. `plan` shows the exact diff before any change. The most common IaC tool in job specs. S3 state with native locking needs no extra table | A second language (HCL). State must be stored and protected |
| AWS CDK (Python) | Same language as the backend. Typed constructs | Needs Node and a bootstrap stack in the account. Synthesises CloudFormation, so the reviewed diff is a less readable change set. Heavier than ten resources warrant |
| Console clicks plus a runbook | Fastest the first time | Can't be rebuilt, reviewed or torn down reliably. Breaks CLAUDE.md §6 |

## Decision

We will provision all AWS resources with **Terraform**. The settings spec 003 builds on:

- **Versions:** Terraform `>= 1.10`, AWS provider `~> 6.0`. Both are pinned in `infra/versions.tf`, and `.terraform.lock.hcl` is committed.
- **Region:** `eu-west-1` (Ireland), close to Senus and its users. Every resource lives there, except the billing alarm, which AWS only supports in `us-east-1` (a second provider alias).
- **State:** an S3 backend with native lockfile locking (`use_lockfile = true`, available since Terraform 1.10). There is no DynamoDB table. The state bucket is versioned, encrypted and private. A tiny `infra/bootstrap/` configuration creates it, and its own state is local and committed to nothing.
- **Layout:**
  - `infra/bootstrap/`: the state bucket.
  - `infra/prod/`: everything else, in a few files by concern (`network.tf`, `compute.tf`, `iam.tf`, `storage.tf`, `alarms.tf`).

  No modules: at this size they add indirection without reuse.
- **Who runs it:** the founder, from their machine, with their own AWS credentials (an SSO or CLI profile, never committed). An agent may run `terraform fmt`, `validate` and `plan`. Only the founder runs `apply`, after reading the plan and its cost estimate (CLAUDE.md §12). Jenkins doesn't run Terraform, because it stays local with no AWS credentials (ADR-0009).
- **Tags:** every resource gets `project = "senus-board-report"`, `env = "prod"` and `managed-by = "terraform"`, through the provider's `default_tags`.

## Consequences

- **Easier:**
  - The whole environment can be created, reviewed and destroyed from the repo.
  - `terraform plan` output can go straight into PRs and the README's architecture section.
- **Harder:**
  - The state file holds resource IDs and must not leak. It lives in a private, encrypted bucket, and `*.tfstate*` is git-ignored.
  - A second language sits in the repo.
- **Accepted:** `apply` is a manual founder step, not a pipeline stage. It is fine for one environment and one operator, and keeps credentials off Jenkins.
- **Follow-up:**
  - Spec 003 writes `infra/`, the bootstrap, and a short `infra/README.md` with the plan and apply steps.
  - `.gitignore` gets the Terraform patterns.
  - `.coderabbit.yaml`'s `infra/**` rules already apply.
- **Revisit** if we add a second environment (staging) or move Jenkins to EC2. Then a `plan` stage in CI and per-environment directories or workspaces become worth it.
