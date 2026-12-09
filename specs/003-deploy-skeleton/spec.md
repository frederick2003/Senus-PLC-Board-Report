# 003: Deploy skeleton

| | |
| --- | --- |
| **Status** | Approved, 3 Dec 2026 |
| **Sprint** | Approve in 2; build in 3 (live URL by **Tue 8 Dec**) |
| **Depends on** | 001 (shipped), ADR-0003, ADR-0009 (accepted) |
| **Unblocks** | Every later deploy: 004's extracted data, 005's Board Report, 006's AI layer |
| **Linear** | [003 Deploy skeleton](https://linear.app/myzentry/project/003-deploy-skeleton-b5f49cbdffed) |

## Requirements

### Context

The app runs only on a laptop. The deadline is 21 Dec (CLAUDE.md §1), and the brief asks for a deployed URL on AWS. The plan is to deploy the **current** app (spec 001's landing page and API status) early, so every later feature lands on a live environment rather than being deployed for the first time in the final week.

ADR-0009 decided the shape:

- **Host:** one EC2 instance running the compose stack behind Caddy, with no SSH (SSM Session Manager only).
- **Images and secrets:** images in ECR tagged by SHA; secrets in SSM Parameter Store.
- **Backups:** nightly `pg_dump` to S3, plus write-once pre-deploy dumps for releases that migrate.
- **Deploys:** a founder-run `deploy.sh`, with a rollback that never builds.

ADR-0003 decided Terraform (`eu-west-1`, S3 state, only the founder applies). This spec turns those decisions into code.

### User stories

- **US-1:** As the **founder**, I want one command to release `main` to a live HTTPS URL and to confirm it's healthy, so that every feature from now on is demoable in prod.
- **US-2:** As the **founder**, I want one command to roll back to the previous release, including its database if the release migrated, so that a bad deploy before the demo is recoverable in minutes.
- **US-3:** As an **assessor**, I want the whole AWS environment defined in reviewable Terraform with least-privilege IAM, so that I can see it's reproducible and secure.
- **US-4:** As the **founder**, I want the cost capped and visible, so that the demo environment can't surprise me.

### Acceptance criteria

Each AC names how it's verified. Evidence goes in [Verification](#verification) when the spec ships.

**Infrastructure**

- **AC-1:** `terraform -chdir=infra/prod validate` and `terraform fmt -check -recursive infra` pass, and `terraform plan` shows only the resources in [Design §2](#2-terraform). *Verify:* command output in the PR.
- **AC-2:** The instance has no inbound rule other than TCP 80 and 443, no key pair, and requires IMDSv2. *Verify:* `aws ec2 describe-instances` and `describe-security-groups` output.
- **AC-3:** **SSM read scope (CodeRabbit, PR #40).** Using the instance role's credentials (an SSM session on the instance), `aws ssm get-parameter --name /senus/prod/jwt-secret --with-decryption` exits 0, and a `get-parameter` on a parameter outside `/senus/prod/` returns `AccessDenied`. *Verify:* the commands and exit codes, **never the value**.
- **AC-4:** The S3 bucket blocks all public access and is encrypted. Objects under `backups/nightly/` expire after 14 days. Objects under `backups/pre-deploy/` have no expiry. The bucket is **versioned**, and noncurrent versions expire after 30 days, so an overwrite by the instance role can be recovered within a month (added 9 Dec after CodeRabbit's review of PR #50). **Effective retention of a nightly dump is therefore about 44 days:** it is current for 14 days, then noncurrent for 30. So about 44 nightly dumps of a few MB each are stored at any time, plus the rare overwritten document. That is well under $0.10 a month. *Verify:* `get-public-access-block`, `get-bucket-encryption`, `get-bucket-versioning` and `get-bucket-lifecycle-configuration` output.
- **AC-5:** An AWS Budget exists at the agreed threshold (a monthly cost budget, default USD 25) and emails the founder at 85% of actual and 100% of forecast spend. *Verify:* `aws budgets describe-budgets` and `aws budgets describe-notifications-for-budget` output, plus `aws budgets describe-subscribers-for-notification` for each of the two notifications, showing the founder's address as an `EMAIL` subscriber. AWS Budgets has no way to send a test notification, so whether an email is actually delivered can't be checked on demand. The founder confirms delivery when the first alert arrives, and the address is re-checked with `describe-subscribers-for-notification` after every apply that touches `budget.tf`. (Changed 6 Dec, SEN-48: CloudWatch billing alerts can't be enabled on this account, so the billing alarm and SNS topic became a Budget.)

**Release**

- **AC-6:** `bash ci/scripts/deploy.sh` run from a clean checkout of `main` does the following: builds and pushes `senus-api:<sha>` and `senus-web:<sha>`, or reuses them if present; brings the stack up on the instance; and exits 0 only when `https://<host>/` returns 200 and contains `API: ready`. *Verify:* script output and a screenshot of the live page.
- **AC-7:** `deploy.sh` refuses to build when the tree is dirty, when `HEAD` isn't `origin/main`, or when the given `--sha` isn't `HEAD`. It exits non-zero before touching AWS. *Verify:* the `ci/scripts/tests/` bats tests, plus manual runs.
- **AC-8:** The site serves a valid Let's Encrypt certificate for `<eip-with-dashes>.sslip.io`, and HTTP redirects to HTTPS. *Verify:* `curl -vI` output.
- **AC-9:** Only Caddy publishes host ports in prod. The API and Postgres aren't reachable from the internet. *Verify:* `docker compose ps` on the instance, and `curl` to `:8000` and `:5432` from outside timing out.
- **AC-10:** Secrets reach containers only through the root-only (`0600`) env file written at deploy time from SSM. No secret appears in the repo, Terraform state, image layers or logs. *Verify:* `stat` of the env file, `grep` of the state file and `docker history`, all showing no secret values.

**Rollback and backups (CodeRabbit, PR #40)**

- **AC-11:** `deploy.sh --rollback <sha>` never builds. It redeploys the existing images for `<sha>`, and fails before changing anything if either image is missing. *Verify:* a rollback to a real previous SHA, then one to a made-up SHA.
- **AC-12:** **Restore points follow the schema, not the SHA** (Design §4).
  - Before any start that will run a migration (the database's `alembic_version` differs from the image's `alembic heads`), the instance writes a new, uniquely named dump, `backups/pre-deploy/<utc-timestamp>-<db-revision>.dump`. Every attempt gets its own dump, and none is ever overwritten.
  - Writers (`api`, `web`) are stopped **before** the dump, so no write can land between the dump and the migration.
  - `deploy.sh --rollback <sha> --restore` **always** restores the newest dump taken at that SHA's schema revision into a freshly recreated database, then starts that SHA's images. That holds even when the revisions already match. It fails before changing anything if no such dump exists. Without `--restore`, a rollback across a migration stops before any change.
  - A rollback uses **that SHA's own release files** (compose files, Caddyfile, scripts), stored once at release time, never the current checkout's.
  - *Verify:* a drill on the first real migrating release, spec 004's data-model migration (004 G1):
    1. Release it.
    2. Roll back with `--restore` and confirm the previous image is healthy and the new tables are gone.
    3. Write a test row on the rolled-back release.
    4. Release the migration again and confirm a second, distinct dump that contains the test row.
    5. Roll back again and confirm the test row survives.
    6. From a later non-migrating release, roll back across the migration and confirm it picks the right dump.
- **AC-13:** A nightly `pg_dump` lands in `backups/nightly/`, and `ci/scripts/restore.sh <key>` restores one into the running stack. *Verify:* a timer-triggered dump listed in S3, plus one restore drill.

**Docs**

- **AC-14:** `docs/runbooks/deploy.md` covers:
  - first-time setup (bootstrap, `apply`, putting the SSM secrets, the first deploy);
  - releases and rollback, with and without a restore;
  - restoring from a nightly dump;
  - opening a shell through SSM;
  - stopping the instance after assessment.

  The README's architecture section names the live URL. *Verify:* a founder walkthrough.

### Out of scope, and what is cut first

- **Out of scope:**
  - CD in Jenkins (ADR-0009);
  - a staging environment, HA, autoscaling, RDS or ECS;
  - deploying 004's data (it lands when 004 ships);
  - auth (spec 005).
- **Cut first if 003 runs late:**
  1. A custom domain (sslip.io is the baseline anyway).
  2. The bats tests for `deploy.sh`'s refusals (AC-7 falls back to manual runs).
  3. The nightly timer (AC-13), if the pre-deploy dump path works. It's added in Sprint 4 before the data matters.

### Decisions in this spec

- **The default VPC and a public subnet.** One instance with a public EIP gains nothing from a custom VPC at this scale. A custom VPC is a post-submission item.
- **Terraform never holds secret values.** It creates no SSM parameters with values. The founder puts them with `aws ssm put-parameter --type SecureString` (runbook), so the state file stays secret-free (AC-10).
- **Lean sizing (founder, 6 Dec, SEN-48).** This is a demo, so cost matters: a `t3.small` with a persistent 2 GB swap file, a 20 GB root volume, ECR keeping the last 5 images, and a USD 25 Budget. `instance_type` is a variable and the escape hatch: if the stack runs out of memory, raise it (e.g. `t3.medium`) and re-apply. ADR-0009's `t3.medium` and 30 GB are the starting point it refines, not a decision it reverses.
- **Stopped during development (founder, 6 Dec, SEN-48).** The instance is stopped between working sessions and kept running from submission. The EIP keeps the URL stable across a stop and start.
- **IMDS hop limit 2.** The `api` container needs the instance role for S3 documents, and a container on the Docker bridge is one hop further from IMDS, so the hop limit is 2. The trade-off: **any** container, `web` included, can reach IMDSv2 and use the role. It's accepted because there is one user, the role's IAM scope is small (Design §3), and `web` only proxies to `api`. Follow-up if time allows: block `169.254.169.254` from the `web` container.
- **A Budget instead of a billing alarm (founder, 6 Dec, SEN-48).** CloudWatch billing alerts can't be enabled on this account. An `aws_budgets_budget` needs no `us-east-1` provider alias or SNS topic. The founder created it in the console first, and Terraform adopts it with an `import` block (AC-5).
- **Release files go through S3**, and **restore points are keyed by schema revision and timestamp**. Both change details of ADR-0009 (the instance role's S3 prefixes, and the `<sha>.dump` key with a conditional put). They are recorded in **ADR-0011**, which supersedes ADR-0009 in part, per ADR-0001 and ADR-0008. ADR-0011 is Proposed in this PR.

## Design

### 1. Files

```
infra/
  README.md                 plan/apply steps, cost, teardown
  bootstrap/main.tf         state bucket (versioned, encrypted, private); local state
  prod/
    versions.tf             terraform >= 1.10, aws ~> 6.0, S3 backend (use_lockfile)
    variables.tf            region, instance_type, budget_email, budget_limit_usd, existing_budget_name
    network.tf              default VPC lookup, security group, EIP
    compute.tf              AL2023 AMI (SSM public parameter), instance; user_data.sh
    iam.tf                  role, instance profile, policies (Design §3)
    storage.tf              bucket, versioning, public-access block, SSE-S3, lifecycle; 2 ECR repos
    budget.tf               monthly AWS Budget, adopted with an import block (AC-5)
    outputs.tf              instance_id, public_ip, site_address, bucket, ecr urls
  prod/terraform.tfvars.example   (real tfvars git-ignored: budget_email, existing_budget_name)
  prod/backend.hcl.example        (real backend.hcl git-ignored: the state bucket name)
  .tflint.hcl               tflint with the aws ruleset
docker-compose.prod.yml     override: ECR images, no host ports (!reset), caddy service
deploy/Caddyfile            {$SITE_ADDRESS} → reverse_proxy web:3000
deploy/remote-apply.sh      runs on the instance (see §4)
deploy/backup.sh            pg_dump to a local file, then upload (nightly and pre-deploy)
deploy/restore.sh           recreate the database and pg_restore a named dump
deploy/senus-backup.service, .timer
ci/scripts/deploy.sh        release / rollback driver (runs on the founder's machine)
ci/scripts/restore.sh       restore a named dump
docs/runbooks/deploy.md
```

`backend/docker-entrypoint.sh`'s comment about "a one-off ECS task" is corrected: migrations run on start-up (ADR-0009).

### 2. Terraform

| Resource | Settings |
| --- | --- |
| `aws_instance` | `t3.small` by default (`var.instance_type`, the escape hatch), standard CPU credits, AL2023 x86_64 (latest, from the SSM public parameter), in the default subnet of `var.availability_zone` (default `eu-west-1a`). `ami` and `subnet_id` are in `ignore_changes`, so neither a newer AMI nor a changed subnet lookup ever replaces the host that holds the database, 20 GB gp3 encrypted, `metadata_options.http_tokens = "required"` (hop limit 2, for containers), no `key_name`. `user_data` creates a persistent 2 GB swap file (`/etc/fstab`), installs Docker, the compose plugin and the AWS CLI, and creates `/opt/senus` |
| `aws_eip` | attached to the instance |
| `aws_security_group` | inbound 80 and 443 from `0.0.0.0/0` and `::/0`; outbound all |
| `aws_iam_role` + instance profile | see §3 |
| `aws_s3_bucket` | `senus-board-report-<account-id>`. Public-access block on, SSE-S3 (AES256). Lifecycle: `backups/nightly/` expires after 14 days; `backups/pre-deploy/` and `releases/` never expire |
| `aws_ecr_repository` × 2 | `senus-api` and `senus-web`, `IMMUTABLE` tags, scan on push. Lifecycle: keep the last 5 **tagged** images (`tagPatternList = ["*"]`, so a rollback reaches the last 5 releases), and expire **untagged** images after 1 day. Images are pushed without attestations (§4), so a tag is one manifest and no live image's parts are counted as untagged |
| `aws_budgets_budget` | Monthly `COST` budget, default USD 25 (`var.budget_limit_usd`). Emails `var.budget_email` at 85% of `ACTUAL` and 100% of `FORECASTED` spend. Adopted from the console with an `import` block, so its name equals `var.existing_budget_name` |

Tags come from the provider's `default_tags` (ADR-0003).

### 3. IAM (instance role)

| Statement | Actions | Resources |
| --- | --- | --- |
| Managed | `AmazonSSMManagedInstanceCore` | (managed) |
| Parameters | `ssm:GetParameter`, `ssm:GetParameters`, `ssm:GetParametersByPath` | `arn:…:parameter/senus/prod/*`, plus the path `arn:…:parameter/senus/prod` itself, which `GetParametersByPath` authorises against |
| Decrypt | `kms:Decrypt` | the `aws/ssm` key, with condition `kms:ViaService = ssm.eu-west-1.amazonaws.com` |
| **Deny outside prefix** | same three `ssm:Get*` | `NotResource`: `arn:…:parameter/senus/prod/*`, `arn:…:parameter/senus/prod`, and AWS's public `arn:aws:ssm:<region>::parameter/aws/service/*` (e.g. the AL2023 AMI ID), which stays readable (ADR-0009, AC-3) |
| Documents and backups | `s3:GetObject`, `s3:PutObject` | `bucket/documents/*`, `bucket/backups/*` |
| Releases | `s3:GetObject` | `bucket/releases/*` |
| List | `s3:ListBucket` | bucket, with a `s3:prefix` condition on those three prefixes |
| ECR pull | `ecr:BatchGetImage`, `ecr:GetDownloadUrlForLayer` | the two repos |
| ECR token | `ecr:GetAuthorizationToken` | `*` (the API needs it) |

### 4. Release flow

```mermaid
sequenceDiagram
  actor F as Founder
  participant D as deploy.sh (laptop)
  participant E as ECR
  participant S as S3
  participant I as EC2 (SSM)
  F->>D: deploy.sh   (or --rollback <sha> [--restore])
  D->>D: guards: clean tree, HEAD == origin/main (release only)
  D->>E: tags present? release: build+push if absent · rollback: fail if absent
  alt release
    D->>S: upload releases/<sha>/ from this checkout, only if absent (never overwritten)
  else rollback
    D->>S: releases/<sha>/ must exist, or stop before any change
  end
  D->>I: send-command: remote-apply.sh <sha> [--restore]
  I->>S: fetch releases/<sha>/ and SSM params → /opt/senus/.env (0600)
  I->>E: docker compose pull <sha>
  I->>I: docker compose up -d --wait db   (first deploy: creates it)
  I->>I: db_rev = SELECT version_num FROM alembic_version  (no table → "empty")
  I->>I: img_rev = alembic heads inside the <sha> api image (no DB needed)
  I->>I: write release.json {attempting: <sha>, from_rev: db_rev} before any change
  alt --restore given (explicit, whatever the revisions)
    I->>I: find the newest dump tagged img_rev, or stop
    I->>I: stop api and web; DROP and CREATE the database; pg_restore the dump
  else db_rev is "empty" (first deploy)
    I->>I: nothing to protect: no dump
  else img_rev is ahead of db_rev (a migration will run)
    I->>I: stop api and web (the writers)
    I->>S: backup.sh pre-deploy: dump to a local file, then upload to a new unique key
  else img_rev is behind db_rev (rollback without --restore)
    I->>I: stop: nothing changed (exit 7)
  end
  I->>I: docker compose up -d --wait (api migrates on start)
  I->>I: release.json {deployed: <sha>, rev: img_rev}; install/refresh backup timer
  D->>D: smoke: GET https://<host>/ → 200 and "API: ready", 10 tries × 6 s
  D-->>F: exit 0, or non-zero with the failing step
```

- **The decision comes from the database itself.** The live `alembic_version` and the target image's `alembic heads` are compared, not the last deployed SHA. A release whose migration committed but whose start-up failed is therefore handled correctly: the database is already at the new revision, so a rollback sees "behind" and restores.
- **Restore points:** `backups/pre-deploy/<utc-timestamp>-<db-revision>.dump`. Each also carries object metadata (`alembic-revision`, `from-sha`, `to-sha`). A unique key per attempt means a re-release after a rollback gets a fresh dump that includes data written in between. Nothing is ever overwritten, so no conditional put is needed. The dump is written to a local file and uploaded only after `pg_dump` exits 0, so a partial dump never becomes a restore point.
- **Choosing a restore point:** the newest dump whose `alembic-revision` equals the target SHA's head. This holds across any number of non-migrating releases in between (for example, rolling back from C to A when only B migrated).
- **Restoring into a clean database:** `DROP DATABASE` and `CREATE DATABASE`, then `pg_restore` into the empty database. Tables created by the newer migration can't survive the rollback, so re-releasing it later works. The dump includes `CREATE EXTENSION vector`.
- **One release attempt at a time.** `remote-apply.sh` holds an exclusive `flock` on `/opt/senus/deploy.lock` from start to finish, covering the dump, migration, restore and start. A second attempt that finds the lock held exits at once (exit 9), before touching any container, so overlapping attempts can never restart writers between another attempt's dump and its migration. If the SSM command times out, `deploy.sh` exits 4 and **never retries on its own**. The runbook says to check `release.json` and the lock before re-running.
- `remote-apply.sh` is idempotent: re-running a SHA whose revision matches the database neither dumps nor restores, unless `--restore` is given.
- **Release files are immutable per SHA.** `releases/<sha>/` is written once, from a checkout at that SHA, during its release. A rollback reads that SHA's own files, so older images never start with newer configuration. `releases/` therefore has **no expiry** (Design §2's lifecycle is corrected).
- **Writers are stopped for a migrating start.** `api` and `web` are stopped before the dump and stay stopped until the new release starts, so the restore point really is the state before the migration. The cost is a short outage (the dump takes seconds at this data size), which is acceptable for manual deploys.
- **Images are pushed with `docker buildx build --provenance=false --sbom=false`**, so each `<sha>` tag is a single manifest. Attestations and index children would otherwise be stored as untagged images, which ECR's lifecycle rule for untagged images (Design §2) could expire under a live tag.
- `SITE_ADDRESS` comes from the Terraform output (`<ip-with-dashes>.sslip.io`). Caddy's `caddy_data` volume persists certificates across deploys, avoiding Let's Encrypt rate limits.

### 5. Errors

| Failure | Behaviour |
| --- | --- |
| A guard fails (dirty tree, wrong `HEAD`) | Exit 2 before any AWS call, with the reason |
| Image missing on rollback | Exit 3, naming the missing tag; nothing changes |
| `pg_dump` or its upload fails before a migrating start | Nothing is uploaded and nothing migrates. `remote-apply.sh` **restarts the previous release** (`release.json`'s deployed SHA, using its own release files) and confirms it's healthy, then exits 6 |
| Another release attempt holds the lock | Exit 9 before any change |
| Rollback across a migration without `--restore` | Exit 7 before any change, naming the revisions and the dump it would use |
| No dump at the target's revision | Exit 8 before any change |
| SSM command fails or times out (10 min) | Exit 4, printing the command's stderr from SSM |
| Smoke test fails | Exit 5. The stack is left running for diagnosis; the runbook says to roll back |

### 6. Test plan

- **Static:** `terraform fmt` and `validate`, plus `tflint`, run as a step in `deploy.sh --check`. Jenkins gets no Terraform stage, since it has no AWS credentials (ADR-0003).
- **Script:** bats tests for `deploy.sh`'s guards and argument handling, with `aws` and `docker` stubbed on `PATH` (AC-7, AC-11's missing-image branch). They run in the backend gate's container, or are cut (see cut list).
- **Restore logic:** the revision comparison and dump selection (newest dump at a revision, with and without intermediate releases) are a small function in `remote-apply.sh`, tested with bats against fixture listings.
- **Live drills** (founder-run, evidence recorded): first deploy (AC-6, AC-8, AC-9), SSM scope (AC-3), the AC-12 drill sequence, nightly dump and restore (AC-13).

### 7. Cost (estimated; checked at `plan`)

| Item | Per month (eu-west-1, on demand) |
| --- | --- |
| t3.small | about $17 |
| Public IPv4 | about $4 |
| 20 GB gp3 | about $2 |
| S3, ECR | under $1 |
| **Total** | **about $23** while running. Stopped (as during development), about $6: the EIP and the volume are still charged |

These are estimates; the founder checks them against the `plan` before `apply`.

## Tasks

Each group is one Linear issue (`[S3] 003 G<k>`). Each task is one PR, unless it's tiny.

### G1: Terraform foundation (AC-1, AC-2, AC-4, AC-5): founder applies

- [x] T1 `infra/bootstrap` state bucket, and `.gitignore` for Terraform files. *Test:* `validate`.
- [x] T2 `infra/prod` network, compute, storage and the Budget (Design §2). *Test:* `fmt`, `validate`, `tflint`; the founder attaches the `plan` and its cost to the PR before `apply`.
- [x] T3 IAM role and policies (Design §3). *Test:* `plan`; AC-3 is verified in G3.
- [ ] T4 **Founder:** bootstrap `apply`, then put the three SSM SecureStrings (the first one creates the `aws/ssm` key that `iam.tf` looks up), then prod `apply` (`infra/README.md`). *Evidence:* AC-2, AC-4, AC-5.

### G2: Prod compose and Caddy (AC-8, AC-9, AC-10)

- [ ] T5 `docker-compose.prod.yml`, `deploy/Caddyfile`, and the corrected entrypoint comment. *Test:* `docker compose -f docker-compose.yml -f docker-compose.prod.yml config` locally shows no host ports except Caddy's.
- [ ] T6 `deploy/remote-apply.sh` and `deploy/backup.sh`, plus the systemd units. *Test:* shellcheck, and a dry run against a local compose stack where possible.

### G3: deploy.sh and first live deploy (AC-3, AC-6, AC-7, AC-11): **target Tue 8 Dec**

- [ ] T7 `ci/scripts/deploy.sh` (release and rollback) and `restore.sh`. Images are built and pushed with `--provenance=false --sbom=false` (Design §4), so ECR's lifecycle rules can't expire a live image's parts. *Test:* bats guards (AC-7), shellcheck.
- [ ] T8 **Founder:** first release of `main`. *Evidence:* AC-6, AC-8, AC-9, AC-10, and the AC-3 commands.

### G4: Rollback, backups and runbook (AC-11 to AC-14)

- [ ] T9 Rollback drill on 004 G1's migration release, and the nightly-dump check. Lands after 004 G1 merges (about mid-Sprint 3). *Evidence:* AC-11, AC-12, AC-13.
- [ ] T10 `docs/runbooks/deploy.md`, `infra/README.md`, the README's live-URL line, and a `docs/ai-workflow.md` entry. *Evidence:* AC-14.

## Verification

_Filled in as ACs are met: AC → evidence (command output, screenshot, PR)._
