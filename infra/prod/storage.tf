# App bucket: source documents, database backups and per-SHA release files (ADR-0009, ADR-0011).
resource "aws_s3_bucket" "app" {
  bucket = "senus-board-report-${data.aws_caller_identity.current.account_id}"
}

# Versioned, so an overwrite by the instance role (it may put, never delete) is recoverable.
# Noncurrent versions expire after 30 days (lifecycle below), which keeps the cost to cents.
resource "aws_s3_bucket_versioning" "app" {
  bucket = aws_s3_bucket.app.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_public_access_block" "app" {
  bucket = aws_s3_bucket.app.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "app" {
  bucket = aws_s3_bucket.app.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# AC-4: nightly dumps expire after 14 days. backups/pre-deploy/ and releases/ never expire
# (their current versions). Overwritten or expired versions are kept 30 days, then removed.
resource "aws_s3_bucket_lifecycle_configuration" "app" {
  bucket = aws_s3_bucket.app.id

  # AWS applies lifecycle rules to a versioned bucket only once versioning is on.
  depends_on = [aws_s3_bucket_versioning.app]

  rule {
    id     = "expire-nightly-backups"
    status = "Enabled"

    filter {
      prefix = "backups/nightly/"
    }

    expiration {
      days = 14
    }
  }

  rule {
    id     = "abort-incomplete-uploads"
    status = "Enabled"

    filter {}

    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }

  rule {
    id     = "expire-noncurrent-versions"
    status = "Enabled"

    filter {}

    noncurrent_version_expiration {
      noncurrent_days = 30
    }

    expiration {
      expired_object_delete_marker = true
    }
  }
}

# Images tagged by git SHA (ADR-0009).
resource "aws_ecr_repository" "app" {
  for_each = toset(["senus-api", "senus-web"])

  name                 = each.key
  image_tag_mutability = "IMMUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }
}

# Keep the last 5 tagged images per repository (a rollback can reach the last 5 releases),
# and expire untagged ones after a day. deploy.sh pushes with --provenance=false --sbom=false,
# so each SHA tag is one manifest with no untagged attestation or index children to lose.
resource "aws_ecr_lifecycle_policy" "app" {
  for_each = aws_ecr_repository.app

  repository = each.value.name
  policy = jsonencode({
    rules = [
      {
        rulePriority = 1
        description  = "Expire untagged images after 1 day"
        selection = {
          tagStatus   = "untagged"
          countType   = "sinceImagePushed"
          countUnit   = "days"
          countNumber = 1
        }
        action = { type = "expire" }
      },
      {
        rulePriority = 2
        description  = "Keep the last 5 tagged images"
        selection = {
          tagStatus      = "tagged"
          tagPatternList = ["*"]
          countType      = "imageCountMoreThan"
          countNumber    = 5
        }
        action = { type = "expire" }
      },
    ]
  })
}
