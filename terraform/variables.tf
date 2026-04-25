variable "aws_region" {
  description = "Home region for Lambda and supporting resources."
  type        = string
  default     = "us-east-1"
}

variable "slack_webhook_url" {
  description = "Slack incoming webhook URL. Stored in SSM SecureString."
  type        = string
  sensitive   = true
}

variable "idle_cpu_threshold" {
  description = "CPU % average below which a running EC2 is considered idle."
  type        = number
  default     = 5
}

variable "idle_lookback_days" {
  description = "Lookback window in days for EC2 CPU metrics."
  type        = number
  default     = 14
}

variable "snapshot_age_days" {
  description = "Minimum age in days before a snapshot is flagged."
  type        = number
  default     = 90
}

variable "schedule_expression" {
  description = "EventBridge cron/rate expression for daily scan."
  type        = string
  default     = "cron(0 13 * * ? *)"  # 9am ET daily
}

variable "function_name" {
  description = "Lambda function name."
  type        = string
  default     = "aws-cost-optimizer"
}

variable "log_retention_days" {
  description = "CloudWatch log group retention in days."
  type        = number
  default     = 14
}
