# infra: Terraform for the prod host

The whole AWS environment for spec 003 (ADR-0003, ADR-0009, ADR-0011):

- `bootstrap/`: the S3 bucket that holds `prod/`'s state. Its own state is local.
- `prod/`: one EC2 instance with an Elastic IP, its security group and IAM role, the app bucket, two ECR repositories and the monthly AWS Budget.

**Only the founder runs `apply`, after reading the plan and its cost** (CLAUDE.md §12). An agent may run `fmt`, `validate`, `tflint` and `plan`. Every `apply`, `destroy` and `stop-instances` below needs explicit confirmation each time.

## Prerequisites

- Terraform `>= 1.10` and the AWS CLI v2.
- An AWS IAM Identity Center (SSO) profile named `senus`, signed in with `aws sso login --profile senus`. Never use root access keys.
- `export AWS_PROFILE=senus` in the shell that runs Terraform.

The commands run from the repo root in Git Bash.

## 1. Bootstrap the state bucket (once)

```bash
terraform -chdir=infra/bootstrap init
terraform -chdir=infra/bootstrap plan -out=bootstrap.tfplan
terraform -chdir=infra/bootstrap apply bootstrap.tfplan     # founder, after reading the plan
terraform -chdir=infra/bootstrap output -raw state_bucket
```

`infra/bootstrap/terraform.tfstate` stays on your machine (git-ignored). Keep a copy somewhere safe; losing it only means re-importing one bucket.

## 2. Put the app secrets (before the prod apply)

The three SecureStrings are put by hand, never through Terraform, so the state file holds no secrets (spec 003 AC-10). The first SecureString also makes AWS create the `aws/ssm` KMS key, which `prod/iam.tf` looks up, so this step comes before the prod `plan`.

`read -rs` keeps each value off the screen and out of shell history. Don't `echo` them.

In Git Bash on Windows, `MSYS2_ARG_CONV_EXCL='*'` stops Git Bash from rewriting `/senus/prod/...` into a Windows path before the AWS CLI sees it (quoting doesn't prevent that). It does nothing on macOS or Linux.

```bash
for name in anthropic-api-key jwt-secret postgres-password; do
  read -rsp "/senus/prod/$name: " value; echo
  MSYS2_ARG_CONV_EXCL='*' aws ssm put-parameter --profile senus --region eu-west-1 \
    --name "/senus/prod/$name" --type SecureString --value "$value" --overwrite > /dev/null
  unset value
done
MSYS2_ARG_CONV_EXCL='*' aws ssm describe-parameters --profile senus --region eu-west-1 \
  --parameter-filters Key=Name,Option=BeginsWith,Values=/senus/prod/ --query 'Parameters[].Name'
```

## 3. Prod: init, plan, apply

```bash
cp infra/prod/backend.hcl.example infra/prod/backend.hcl              # fill in the bucket from step 1, and its region
cp infra/prod/terraform.tfvars.example infra/prod/terraform.tfvars    # budget email and the console Budget's name
terraform -chdir=infra/prod init -backend-config=backend.hcl
terraform -chdir=infra/prod plan -out=prod.tfplan
terraform -chdir=infra/prod apply prod.tfplan                         # founder, after reading the plan and its cost
terraform -chdir=infra/prod output
```

- **The Budget is adopted, not created.** `prod/budget.tf` has an `import` block for the Budget made in the console, keyed by `<account-id>:<existing_budget_name>`. The plan must show it as `will be imported` (possibly with in-place changes to its limit or notifications), never `must be replaced`. If the name in `terraform.tfvars` is wrong, the plan fails with "not found". The console Budget was made at USD 50 (6 Dec), so expect an in-place change of its limit to `budget_limit_usd` (default 25) and of its notifications.
- **After a `destroy`**, the Budget is gone too, so delete the `import` block (or recreate the Budget in the console) before the next `apply`.
- **AMI updates don't replace the instance.** `ami` is in `ignore_changes`, because Postgres lives on the root volume. **Don't replace the instance until spec 003 T7 lands `restore.sh`.** `user_data.sh` installs Docker, the AWS CLI and swap, but it doesn't restore a dump or start the app, so `terraform apply -replace=aws_instance.host` would leave an empty host. Once `restore.sh` exists, the procedure is to take a dump to `backups/pre-deploy/` in the app bucket, replace the instance, deploy, and restore that dump (the runbook from spec 003 G4).

The plan should list only these resources (spec 003 AC-1): the instance, the EIP, the security group with four ingress rules and two egress rules, the IAM role, instance profile, managed-policy attachment and inline policy, the app bucket with its versioning, public-access block, encryption and lifecycle, two ECR repositories with their lifecycle policies, and the imported Budget.

## Cost (estimates, eu-west-1 on demand, checked at `plan`)

| Item | Per month |
| --- | --- |
| t3.small (running all month) | about $17 |
| Public IPv4 (the EIP, charged running or stopped) | about $4 |
| 20 GB gp3 (charged running or stopped) | about $2 |
| S3 and ECR | under $1 |
| **Total** | **about $23 running; about $6 while stopped** |

The AWS Budget emails at 85% of actual spend and at 100% of forecast spend (default limit USD 25). If 2 GB of RAM plus 2 GB of swap isn't enough, raise `instance_type` (for example `t3.medium`, about $33) in `terraform.tfvars` and re-apply.

## Stop and start

The instance is **stopped during development** and kept running from submission. The EIP keeps the URL stable across a stop and start, and the data on the root volume survives.

```bash
ID=$(terraform -chdir=infra/prod output -raw instance_id)
# Stop, and wait until it is fully stopped: a start sent while it is still `stopping` is refused.
aws ec2 stop-instances  --profile senus --region eu-west-1 --instance-ids "$ID"
aws ec2 wait instance-stopped --profile senus --region eu-west-1 --instance-ids "$ID"
# Start (later)
aws ec2 start-instances --profile senus --region eu-west-1 --instance-ids "$ID"
aws ec2 wait instance-running --profile senus --region eu-west-1 --instance-ids "$ID"
aws ec2 describe-instances --profile senus --region eu-west-1 --instance-ids "$ID" \
  --query 'Reservations[].Instances[].State.Name'
```

## Teardown

`destroy` deletes the host and its database, and the cleanup below deletes **everything in the app bucket, backups included**. If the data matters:

1. Take a final dump to the bucket.
2. Copy the backups you want to keep **to your own machine** (outside the app bucket).
3. Check the copy before running any cleanup.

```bash
bucket="$(terraform -chdir=infra/prod output -raw bucket)"
aws s3 cp "s3://$bucket/backups/" ./senus-final-backups/ --recursive --profile senus
ls -l ./senus-final-backups/*/                                       # check the files are there and not empty
```

Then empty the bucket and the ECR repositories, and destroy:

```bash
# The app bucket and ECR repositories must be empty before destroy (no force-delete, so nothing is lost by accident).
# The bucket is versioned, so delete every version and delete marker; `aws s3 rm` would only add markers.
# A delete-objects call takes at most 1,000 keys, and --max-items doesn't cap the two lists together,
# so the query caps the combined batch. It stops on the first error instead of retrying it forever.
empty_app_bucket() {
  local bucket page response
  bucket="$(terraform -chdir=infra/prod output -raw bucket)" || return 1
  while :; do
    page=$(aws s3api list-object-versions --profile senus --bucket "$bucket" --max-items 1000 --output json \
      --query '{Objects: ([not_null(Versions, `[]`), not_null(DeleteMarkers, `[]`)][][].{Key: Key, VersionId: VersionId})[:1000], Quiet: `true`}') || return 1
    case "$page" in *'"Key"'*) ;; *) return 0 ;; esac
    # Quiet mode returns only the keys that failed, so any "Errors" in the response is a failure.
    response=$(aws s3api delete-objects --profile senus --bucket "$bucket" --delete "$page" --output json) || return 1
    case "$response" in *'"Errors"'*) printf '%s\n' "$response" >&2; return 1 ;; esac
  done
}
empty_app_bucket || echo "Bucket cleanup failed (see above). Fix it before running destroy." >&2
for repo in senus-api senus-web; do
  ids=$(aws ecr list-images --profile senus --region eu-west-1 --repository-name "$repo" --query 'imageIds[*]' --output json)
  [ "$ids" != "[]" ] && aws ecr batch-delete-image --profile senus --region eu-west-1 --repository-name "$repo" --image-ids "$ids"
done
terraform -chdir=infra/prod destroy                                   # founder, after reading the plan, and only if the cleanup reported no error
```

The state bucket (`bootstrap/`) is left in place; it costs cents. To remove it as well, empty every object version, then `terraform -chdir=infra/bootstrap destroy`. The SSM parameters are not managed by Terraform: delete them with `aws ssm delete-parameters` if they are no longer needed.

## Static checks

Run before every PR that touches `infra/` (spec 003 Design §6). With Terraform and tflint installed locally:

```bash
terraform fmt -check -recursive infra
terraform -chdir=infra/bootstrap init -backend=false && terraform -chdir=infra/bootstrap validate
terraform -chdir=infra/prod init -backend=false && terraform -chdir=infra/prod validate
# --recursive reads config per directory, so pass the shared file explicitly, or the aws plugin
# isn't applied to bootstrap/ and prod/.
(cd infra && tflint --init && tflint --recursive --config="$(pwd)/.tflint.hcl")
```
