terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.7"
    }
  }
}

variable "region" {
  description = "Single AWS region to scan on a schedule"
  type        = string
  default     = "ap-south-1"
}

variable "account_id" {
  description = "Expected AWS account for deployment"
  type        = string
  validation {
    condition     = can(regex("^[0-9]{12}$", var.account_id))
    error_message = "Enter a 12-digit AWS account ID."
  }
}

variable "enable_schedule" {
  type        = bool
  description = "Enable the daily scan after verifying a manual invocation"
  default     = false
}

provider "aws" {
  region              = var.region
  allowed_account_ids = [var.account_id]
  default_tags {
    tags = { Project = "CloudScope" }
  }
}

locals {
  name = "cloudscope-${var.region}"
  read = jsondecode(file("${path.module}/read-policy.json")).Statement[0]
}

# Package only the shared AWS checks and handler, never local state or credentials.
data "archive_file" "scanner" {
  type        = "zip"
  output_path = "${path.module}/scanner.zip"
  dynamic "source" {
    for_each = toset(["__init__.py", "checks.py", "aws.py", "scheduled.py"])
    content {
      filename = "cloudscope/${source.value}"
      content  = file("${path.module}/../cloudscope/${source.value}")
    }
  }
}

resource "aws_cloudwatch_log_group" "scan" {
  name              = "/aws/lambda/${local.name}"
  retention_in_days = 14
}

resource "aws_iam_role" "scan" {
  name = local.name
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "scan" {
  role = aws_iam_role.scan.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      merge(local.read, { Condition = { StringEquals = { "aws:RequestedRegion" = var.region } } }),
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${aws_cloudwatch_log_group.scan.arn}:*"
      }
    ]
  })
}

resource "aws_lambda_function" "scan" {
  function_name    = local.name
  filename         = data.archive_file.scanner.output_path
  source_code_hash = data.archive_file.scanner.output_base64sha256
  role             = aws_iam_role.scan.arn
  handler          = "cloudscope.scheduled.handler"
  runtime          = "python3.13"
  memory_size      = 256
  timeout          = 180
  depends_on       = [aws_iam_role_policy.scan]
}

resource "aws_iam_role" "schedule" {
  name = "${local.name}-scheduler"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "scheduler.amazonaws.com" }
      Action    = "sts:AssumeRole"
      Condition = {
        StringEquals = { "aws:SourceAccount" = var.account_id }
      }
    }]
  })
}

resource "aws_iam_role_policy" "invoke" {
  role = aws_iam_role.schedule.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "lambda:InvokeFunction"
      Resource = aws_lambda_function.scan.arn
    }]
  })
}

resource "aws_scheduler_schedule" "daily" {
  name                = local.name
  state               = var.enable_schedule ? "ENABLED" : "DISABLED"
  schedule_expression = "cron(15 0 * * ? *)"
  flexible_time_window {
    mode = "OFF"
  }
  target {
    arn      = aws_lambda_function.scan.arn
    role_arn = aws_iam_role.schedule.arn
    retry_policy {
      maximum_event_age_in_seconds = 3600
      maximum_retry_attempts       = 1
    }
  }
  depends_on = [aws_iam_role_policy.invoke]
}

output "function_name" {
  value = aws_lambda_function.scan.function_name
}

output "log_group" {
  value = aws_cloudwatch_log_group.scan.name
}
