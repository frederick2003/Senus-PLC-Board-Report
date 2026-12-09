# AC-5: a monthly cost budget that emails the founder. CloudWatch billing alerts can't be
# enabled on this account, so this replaces the billing alarm (founder decision, 6 Dec, SEN-48).

# The founder created this budget in the console first; Terraform adopts it on the first
# apply. If var.existing_budget_name doesn't match its name exactly, the plan fails (not found).
import {
  to = aws_budgets_budget.monthly
  id = "${data.aws_caller_identity.current.account_id}:${var.existing_budget_name}"
}

resource "aws_budgets_budget" "monthly" {
  name         = var.existing_budget_name
  budget_type  = "COST"
  limit_amount = format("%.2f", var.budget_limit_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 85
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.budget_email]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.budget_email]
  }
}
