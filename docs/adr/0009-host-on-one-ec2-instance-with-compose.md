# ADR-0009: Host prod on one EC2 instance running the compose stack; Jenkins stays local

| | |
| --- | --- |
| **Status** | Superseded in part by [ADR-0011](0011-restore-points-by-schema-revision-and-immutable-release-files.md) |
| **Date** | 3 Dec 2026 |
| **Deciders** | Founder (with Claude Code drafting) |
| **Linear** | SEN-46 |
| **Supersedes** | ADR-0002, in part: point 4's move of Jenkins to EC2 (spec 003), point 6's "On EC2" credentials bullet, point 7's CD on merge to `main` (ECR → ECS), and the consequence that the CI bypass exception ends when Jenkins runs on EC2 |

## Context

The target architecture in CLAUDE.md §4 was:

- ECS Fargate services behind an ALB;
- RDS PostgreSQL;
- an SQS-fed worker;
- Jenkins moving to EC2 to run CD.

ADR-0002 planned Jenkins's move to EC2 for spec 003 and a CD stage that deploys to ECS.

On 3 Dec the founder set a **21 Dec deadline** (SEN-45), and the app must be live on AWS by **Tue 8 Dec** so every later feature deploys to it. The ECS design needs a VPC with private subnets, an ALB, RDS, ECS task definitions, service roles and Jenkins on EC2. That is three to four days of infrastructure for no visible gain to the assessed pipeline. Spec 001 already runs the whole app as one docker compose stack, and CI's E2E stage tests that same stack.

## Options considered

| Option | For | Against |
| --- | --- | --- |
| **One EC2 instance running the compose stack (chosen)** | Prod runs the exact stack CI tests. About a day of Terraform. Cheapest | A single host: no autoscaling or zero-downtime deploys. We operate Postgres ourselves |
| ECS Fargate + RDS + ALB (original) | Managed database, rolling deploys, "textbook" AWS | 3–4 days of infrastructure. About 2–3× the monthly cost. More IAM to get right under time pressure |
| AWS App Runner + RDS | Little infrastructure for the web tier | Still needs RDS and VPC connectors. Two services to wire. Less control of the network |
| Lightsail | Simplest console | Weaker IAM integration, less typical for an assessor to see |

## Decision

We will run prod on **one EC2 instance** that runs the same docker compose stack as local development, behind **Caddy** for TLS. **Jenkins stays local** until after submission.

- **Instance:**
  - `t3.medium` (2 vCPU, 4 GB) running Amazon Linux 2023, with a 30 GB encrypted gp3 root volume and an Elastic IP.
  - `user_data` installs Docker and the compose plugin, and registers the SSM agent.
  - Provisioned by Terraform in `eu-west-1` (ADR-0003).
- **Network:**
  - The security group allows inbound 80 and 443 from anywhere, and nothing else. There is **no SSH**: operator access is through **SSM Session Manager** (`AmazonSSMManagedInstanceCore` on the instance role).
  - Only Caddy publishes ports. The web, API and database containers listen on the compose network only. The browser reaches only Next.js, and Next.js calls FastAPI internally (ADR-0004).
- **TLS:** Caddy obtains a Let's Encrypt certificate for `<elastic-ip-with-dashes>.sslip.io`. A custom domain is optional and is the first thing cut (spec 003).
- **Images:**
  - `ci/scripts/deploy.sh` builds the `api` and `web` images for `linux/amd64` and pushes them to two **ECR** repositories, tagged with the git SHA (immutable tags). It builds only from a clean checkout whose `HEAD` is that SHA on `main`, so a tag always names the code it was built from.
  - The instance pulls them with its role. Prod never builds images, so it runs exactly what was built from `main`.
- **Deploy:** `deploy.sh` is run by the founder after a release merge to `main`. Using `aws ssm send-command`, the instance:
  1. pulls the tagged images;
  2. writes the prod env file from SSM;
  3. runs `docker compose up -d --wait`.

  Alembic migrations run on API start-up (`RUN_MIGRATIONS=true`). The script then smoke-tests `https://<host>/`: spec 001's system-status page renders the API's `/health` result on the server, so one request checks Caddy, Next.js, FastAPI and the database. The script fails loudly if the page is down or reports the API unhealthy.
- **Rollback** depends on whether the release changed the schema:
  - **A rollback never builds.** `deploy.sh --rollback <sha>` only tells the instance to pull and run the existing `api` and `web` images for that SHA. It fails before changing anything if either image is missing from ECR. A normal release builds the checked-out SHA only if its tags aren't already in ECR, and otherwise reuses them.
  - **No new migration:** redeploy the previous SHA as above.
  - **New migration:** the previous image can't start against a newer schema, because its `alembic upgrade head` doesn't know the new revision and the entrypoint exits. So before any release that adds a migration, `deploy.sh` first takes a `pg_dump` to S3 (`backups/pre-deploy/<sha>.dump`). **That dump is written once per SHA and never replaced.** The upload uses a conditional put (`If-None-Match: *`), and a re-run of the same SHA keeps the existing dump. So the restore point is always the state before that release's migration. Rollback then restores that dump and redeploys the previous SHA's existing image. Writes made between the deploy and the rollback are lost; for this app they are extraction runs, which can be re-run. Migrations are not written to be backward-compatible with the previous release, which is too much ceremony for one instance with manual deploys.
- **Secrets:**
  - App secrets are SSM Parameter Store SecureStrings under `/senus/prod/`: `anthropic-api-key`, `jwt-secret` and `postgres-password`.
  - At deploy time they are written to a root-only (`0600`) env file on the instance, read by compose. Nothing secret is in the repo, in Terraform variables or in images.
- **Data:**
  - Postgres 16 + pgvector runs as a container on a named volume.
  - A host `systemd` timer runs a nightly `pg_dump` to the S3 bucket (`backups/nightly/`, expiring after 14 days). Pre-deploy dumps under `backups/pre-deploy/` **never expire**, so a release's rollback point lasts as long as the release is deployed. They are small, and the founder deletes old ones by hand.
  - The same bucket holds source documents under `documents/`.
  - The database can also be rebuilt by re-running extraction, at the cost of API spend.
- **Instance role permissions (least privilege, CLAUDE.md §12):**
  - read and write on its own bucket's `documents/` and `backups/` prefixes;
  - `ssm:GetParameter(s)` on `/senus/prod/*` and `kms:Decrypt` for those parameters;
  - an **explicit deny** of `ssm:GetParameter`, `ssm:GetParameters` and `ssm:GetParametersByPath` on every parameter **except** `/senus/prod/*` (`NotResource`). The managed policy below allows those actions on `*`, and IAM allows are a union, so only a deny narrows them. Spec 003 verifies it: reading `/senus/prod/jwt-secret` succeeds, and reading any other parameter returns `AccessDenied`;
  - ECR pull on its two repositories;
  - the managed `AmazonSSMManagedInstanceCore`, for Session Manager and the SSM agent.
- **Cost (approximate, eu-west-1 on-demand, rechecked at `apply`):**
  - t3.medium: about $33 a month;
  - public IPv4: about $4;
  - 30 GB gp3: about $3;
  - S3 and ECR: under $1;
  - **total about $40 a month.** It can be stopped after assessment.
- **Jenkins:** CI keeps running on the developer's machine exactly as ADR-0002 describes (local Docker, smee relay, GitHub App). It holds no AWS credentials and does not deploy. Because Jenkins stays local, **ADR-0002's CI bypass exception, with ADR-0007's recovery path, stays in force until Jenkins moves to EC2**. It no longer ends with spec 003.

## Consequences

- **Easier:**
  - Spec 003 is small enough to land by Tue 8 Dec.
  - Prod matches CI's E2E stack.
  - Debugging means one host and `docker compose logs`.
  - The monthly cost is low.
- **Accepted risks:**
  - **A single point of failure.** An instance failure means downtime until it is re-created from Terraform and the latest dump restored. That is acceptable for a demo with no SLA.
  - **Deploys restart containers, with a few seconds of downtime.** They are manual and infrequent.
  - **Self-managed Postgres.** There is no point-in-time recovery, only nightly dumps. The source documents and the pipeline can rebuild the data.
  - **A rollback across a migration restores the pre-deploy dump**, losing any writes made since that deploy.
  - **CD is a founder-run script, not a Jenkins stage.** The "Jenkins does CD" story in ADR-0002 is deferred. The script is versioned and idempotent, so moving it into a Jenkins stage later is mechanical.
- **Changes elsewhere:**
  - ADR-0002's status becomes "Superseded in part by ADR-0007, ADR-0009".
  - CLAUDE.md §4, §11 and §12 already describe this hosting (SEN-45). §12's instance-role line gains ECR pull.
- **Follow-up:**
  - Spec 003 implements the Terraform, `deploy.sh`, the Caddyfile and prod compose overrides, the backup timer and a deploy runbook.
  - Moving Jenkins to EC2, which would end the bypass exception, is post-submission work.
- **Revisit** if the app needs high availability, more than one instance, or real users with data to protect. Then RDS and ECS (or App Runner), with Jenkins on EC2 running CD, become worth their cost.
