# AWS Cost Optimizer Bot

Daily Lambda that scans your AWS account for idle/unused resources, posts a Slack report with estimated monthly savings, and tags flagged resources.

## What it detects

| Category | Logic |
|---|---|
| Idle EC2 | Running instances with CPU < 5% average over 14 days |
| Unattached EBS | Volumes in `available` state |
| Old Snapshots | Self-owned snapshots older than 90 days (skips AMI-backing) |
| Unused Elastic IPs | Allocated EIPs with no association |

All enabled regions are scanned automatically.

## Exclusion

Tag any resource with `cost-optimizer:ignore=true` to skip it permanently.

## Architecture

```
EventBridge (cron daily) → Lambda (Python 3.12)
                               ├─ boto3 scan all regions
                               ├─ tag flagged: cost-optimizer:flagged=YYYY-MM-DD
                               └─ POST → Slack webhook (SSM SecureString)
```

## Deploy

### Prerequisites
- Terraform >= 1.5
- AWS credentials with IAM permissions to create Lambda/IAM/EventBridge/SSM
- Slack incoming webhook URL

### Steps

```bash
# 1. install dev deps + run tests
make install
make test

# 2. init Terraform
make tf-init

# 3. plan (enter Slack webhook when prompted)
make tf-plan

# 4. deploy
make tf-apply

# 5. smoke test
make invoke
```

### Manual webhook update

To change the Slack webhook without re-running Terraform:

```bash
aws ssm put-parameter \
  --name /aws-cost-optimizer/slack-webhook-url \
  --value "https://hooks.slack.com/services/..." \
  --type SecureString \
  --overwrite
```

## Pricing estimates

Prices are approximate us-east-1 on-demand rates hardcoded in `src/pricing.py`.
For exact current pricing see [AWS EC2 pricing](https://aws.amazon.com/ec2/pricing/on-demand/),
[EBS pricing](https://aws.amazon.com/ebs/pricing/), and
[Elastic IP pricing](https://aws.amazon.com/ec2/pricing/on-demand/#Elastic_IP_Addresses).

## v2 ideas

- Auto-stop idle EC2 after N days flagged (opt-in via variable)
- RDS, NAT Gateway, idle ALB scanners
- Cost Explorer integration for actuals vs estimates
- Slack interactive buttons for approve/ignore actions
- Multi-account / AWS Organizations support
