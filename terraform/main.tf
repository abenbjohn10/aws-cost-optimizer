locals {
  src_dir      = "${path.module}/../src"
  package_path = "${path.module}/../dist/lambda.zip"
}

# ── Packaging ──────────────────────────────────────────────────────────────
data "archive_file" "lambda_zip" {
  type        = "zip"
  source_dir  = local.src_dir
  output_path = local.package_path
}

# ── SSM — Slack webhook ────────────────────────────────────────────────────
resource "aws_ssm_parameter" "slack_webhook" {
  name  = "/aws-cost-optimizer/slack-webhook-url"
  type  = "SecureString"
  value = var.slack_webhook_url

  lifecycle {
    # Allow out-of-band updates via Console/CLI without Terraform drift
    ignore_changes = [value]
  }
}

# ── CloudWatch log group ───────────────────────────────────────────────────
resource "aws_cloudwatch_log_group" "lambda" {
  name              = "/aws/lambda/${var.function_name}"
  retention_in_days = var.log_retention_days
}

# ── Lambda function ────────────────────────────────────────────────────────
resource "aws_lambda_function" "cost_optimizer" {
  function_name    = var.function_name
  description      = "Daily scan for idle/unused AWS resources. Posts Slack cost report."
  filename         = data.archive_file.lambda_zip.output_path
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256
  role             = aws_iam_role.lambda.arn
  handler          = "lambda_function.handler"
  runtime          = "python3.12"
  memory_size      = 512
  timeout          = 300

  environment {
    variables = {
      SLACK_WEBHOOK_SSM_PARAM = aws_ssm_parameter.slack_webhook.name
    }
  }

  depends_on = [
    aws_cloudwatch_log_group.lambda,
    aws_iam_role_policy_attachment.lambda,
  ]
}

# ── EventBridge — daily trigger ────────────────────────────────────────────
resource "aws_cloudwatch_event_rule" "daily" {
  name                = "${var.function_name}-daily"
  description         = "Trigger cost optimizer Lambda on schedule."
  schedule_expression = var.schedule_expression
}

resource "aws_cloudwatch_event_target" "lambda" {
  rule      = aws_cloudwatch_event_rule.daily.name
  target_id = "CostOptimizerLambda"
  arn       = aws_lambda_function.cost_optimizer.arn
}

resource "aws_lambda_permission" "eventbridge" {
  statement_id  = "AllowEventBridgeInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.cost_optimizer.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.daily.arn
}
