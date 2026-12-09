# Bootstrap: the S3 bucket that holds infra/prod's Terraform state (ADR-0003, spec 003 G1 T1).
# This configuration keeps its own state locally (git-ignored). It is applied once, by the
# founder, before `infra/prod` is initialised. See infra/README.md.

terraform {
  required_version = ">= 1.10"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

variable "region" {
  description = "AWS region for the state bucket (ADR-0003)."
  type        = string
  default     = "eu-west-1"
}

provider "aws" {
  region = var.region

  default_tags {
    tags = {
      project      = "senus-board-report"
      env          = "prod"
      "managed-by" = "terraform"
    }
  }
}

data "aws_caller_identity" "current" {}

resource "aws_s3_bucket" "state" {
  # The account ID keeps the globally unique name stable without hardcoding it.
  bucket = "senus-board-report-tfstate-${data.aws_caller_identity.current.account_id}"
}

resource "aws_s3_bucket_versioning" "state" {
  bucket = aws_s3_bucket.state.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "state" {
  bucket = aws_s3_bucket.state.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "state" {
  bucket = aws_s3_bucket.state.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

output "state_bucket" {
  description = "Pass to `terraform -chdir=infra/prod init -backend-config=backend.hcl` (see infra/README.md)."
  value       = aws_s3_bucket.state.bucket
}
