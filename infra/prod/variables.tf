variable "region" {
  description = "AWS region for every prod resource (ADR-0003)."
  type        = string
  default     = "eu-west-1"
}

variable "instance_type" {
  description = "EC2 instance type. t3.small (2 GB) plus a 2 GB swap file is the lean default; raise it (e.g. t3.medium) if the stack runs out of memory."
  type        = string
  default     = "t3.small"
}

variable "budget_email" {
  description = "Address the AWS Budget emails (85% actual, 100% forecast). Set in the git-ignored terraform.tfvars."
  type        = string
}

variable "budget_limit_usd" {
  description = "Monthly cost budget, in USD."
  type        = number
  default     = 25

  validation {
    condition     = var.budget_limit_usd > 0
    error_message = "budget_limit_usd must be positive."
  }
}

variable "existing_budget_name" {
  description = "Name of the Budget already created in the console. Terraform adopts it by import (budget.tf), so the name must match exactly or the budget is replaced."
  type        = string
}
