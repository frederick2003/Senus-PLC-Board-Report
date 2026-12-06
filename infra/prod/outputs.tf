output "instance_id" {
  description = "For SSM sessions and stop/start (infra/README.md)."
  value       = aws_instance.host.id
}

output "public_ip" {
  description = "The Elastic IP."
  value       = aws_eip.host.public_ip
}

output "site_address" {
  description = "Caddy's SITE_ADDRESS: <eip-with-dashes>.sslip.io (spec 003 Design §4)."
  value       = "${replace(aws_eip.host.public_ip, ".", "-")}.sslip.io"
}

output "bucket" {
  description = "App bucket: documents/, backups/, releases/."
  value       = aws_s3_bucket.app.bucket
}

output "ecr_repository_urls" {
  description = "ECR repository URLs, by name."
  value       = { for name, repo in aws_ecr_repository.app : name => repo.repository_url }
}

output "budget_name" {
  description = "The monthly cost budget (AC-5)."
  value       = aws_budgets_budget.monthly.name
}
