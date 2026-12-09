# Instance role, least privilege (spec 003 Design §3, ADR-0009, ADR-0011, CLAUDE.md §12).

locals {
  # GetParametersByPath authorises against the path itself, so the path and its children
  # are both named, in the allow and in the deny's NotResource.
  ssm_prod_parameter_arns = [
    "arn:${data.aws_partition.current.partition}:ssm:${var.region}:${data.aws_caller_identity.current.account_id}:parameter/senus/prod",
    "arn:${data.aws_partition.current.partition}:ssm:${var.region}:${data.aws_caller_identity.current.account_id}:parameter/senus/prod/*",
  ]
  ssm_read_actions = ["ssm:GetParameter", "ssm:GetParameters", "ssm:GetParametersByPath"]
}

data "aws_iam_policy_document" "assume_ec2" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "host" {
  name               = "senus-prod-host"
  assume_role_policy = data.aws_iam_policy_document.assume_ec2.json
}

resource "aws_iam_instance_profile" "host" {
  name = "senus-prod-host"
  role = aws_iam_role.host.name
}

# Session Manager and the SSM agent.
resource "aws_iam_role_policy_attachment" "ssm_core" {
  role       = aws_iam_role.host.name
  policy_arn = "arn:${data.aws_partition.current.partition}:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

# The AWS-managed key for SecureStrings. AWS creates it on the account's first SecureString
# in the region, so the SSM parameters are put before the prod apply (infra/README.md).
data "aws_kms_alias" "ssm" {
  name = "alias/aws/ssm"
}

data "aws_iam_policy_document" "host" {
  statement {
    sid       = "Parameters"
    actions   = local.ssm_read_actions
    resources = local.ssm_prod_parameter_arns
  }

  statement {
    sid       = "Decrypt"
    actions   = ["kms:Decrypt"]
    resources = [data.aws_kms_alias.ssm.target_key_arn]

    condition {
      test     = "StringEquals"
      variable = "kms:ViaService"
      values   = ["ssm.${var.region}.amazonaws.com"]
    }
  }

  # AmazonSSMManagedInstanceCore allows these reads on "*", and allows are a union, so only an
  # explicit deny narrows them to /senus/prod (ADR-0009, AC-3).
  # AWS's public parameters (e.g. the AL2023 AMI ID) stay readable.
  statement {
    sid     = "DenyParametersOutsidePrefix"
    effect  = "Deny"
    actions = local.ssm_read_actions
    not_resources = concat(local.ssm_prod_parameter_arns, [
      "arn:${data.aws_partition.current.partition}:ssm:${var.region}::parameter/aws/service/*",
    ])
  }

  statement {
    sid     = "DocumentsAndBackups"
    actions = ["s3:GetObject", "s3:PutObject"]
    resources = [
      "${aws_s3_bucket.app.arn}/documents/*",
      "${aws_s3_bucket.app.arn}/backups/*",
    ]
  }

  # Release files are written by deploy.sh from the founder's machine; the instance only reads (ADR-0011).
  statement {
    sid       = "Releases"
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.app.arn}/releases/*"]
  }

  statement {
    sid       = "List"
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.app.arn]

    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values   = ["documents/*", "backups/*", "releases/*"]
    }
  }

  statement {
    sid       = "EcrPull"
    actions   = ["ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
    resources = [for repo in aws_ecr_repository.app : repo.arn]
  }

  # GetAuthorizationToken has no resource-level permissions.
  statement {
    sid       = "EcrToken"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "host" {
  name   = "senus-prod-host"
  role   = aws_iam_role.host.id
  policy = data.aws_iam_policy_document.host.json
}
