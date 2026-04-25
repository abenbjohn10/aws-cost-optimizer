output "lambda_function_name" {
  value = aws_lambda_function.cost_optimizer.function_name
}

output "lambda_function_arn" {
  value = aws_lambda_function.cost_optimizer.arn
}

output "lambda_role_arn" {
  value = aws_iam_role.lambda.arn
}

output "slack_ssm_param_name" {
  value = aws_ssm_parameter.slack_webhook.name
}

output "log_group_name" {
  value = aws_cloudwatch_log_group.lambda.name
}

output "eventbridge_rule_name" {
  value = aws_cloudwatch_event_rule.daily.name
}
