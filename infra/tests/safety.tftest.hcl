mock_provider "aws" {}
mock_provider "archive" {}

variables {
  account_id = "111111111111"
}

run "safe_defaults" {
  command = plan

  assert {
    condition     = aws_scheduler_schedule.daily.state == "DISABLED"
    error_message = "The daily schedule must be opt-in."
  }
  assert {
    condition     = aws_cloudwatch_log_group.scan.retention_in_days == 14 && aws_lambda_function.scan.timeout <= 180
    error_message = "Check retention and execution limits."
  }
  assert {
    condition     = jsondecode(aws_iam_role.schedule.assume_role_policy).Statement[0].Condition.StringEquals["aws:SourceAccount"] == var.account_id
    error_message = "Scheduler trust must be scoped to this account."
  }
}

run "reject_invalid_account" {
  command = plan
  variables {
    account_id = "invalid"
  }
  expect_failures = [var.account_id]
}
