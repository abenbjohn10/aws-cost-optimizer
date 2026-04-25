import logging
import os

import boto3

from .scanners.ec2_idle import scan as scan_ec2
from .scanners.ebs_unattached import scan as scan_ebs
from .scanners.snapshots_old import scan as scan_snapshots
from .scanners.eips_unused import scan as scan_eips
from . import slack, tagger

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logger = logging.getLogger(__name__)


def handler(event, context):
    webhook_url = _get_webhook_url()
    account_id = _get_account_id()

    regions = _get_enabled_regions()
    logger.info("scanning %d regions: %s", len(regions), regions)

    all_findings = []
    for region in regions:
        logger.info("--- region %s ---", region)
        try:
            all_findings += scan_ec2(region)
            all_findings += scan_ebs(region)
            all_findings += scan_snapshots(region)
            all_findings += scan_eips(region)
        except Exception as exc:
            logger.error("scan failed for region %s: %s", region, exc)

    total_monthly = sum(f.monthly_cost_usd for f in all_findings)
    logger.info("total findings=%d estimated_monthly=$%.2f", len(all_findings), total_monthly)

    if all_findings:
        tagger.tag_all(all_findings)

    slack.post_report(webhook_url, all_findings, account_id)

    return {
        "flagged": len(all_findings),
        "monthly_savings_usd": round(total_monthly, 2),
    }


def _get_webhook_url() -> str:
    param_name = os.environ["SLACK_WEBHOOK_SSM_PARAM"]
    ssm = boto3.client("ssm")
    resp = ssm.get_parameter(Name=param_name, WithDecryption=True)
    return resp["Parameter"]["Value"]


def _get_account_id() -> str:
    try:
        return boto3.client("sts").get_caller_identity()["Account"]
    except Exception:
        return ""


def _get_enabled_regions() -> list:
    ec2 = boto3.client("ec2")
    resp = ec2.describe_regions(Filters=[{"Name": "opt-in-status", "Values": ["opt-in-not-required", "opted-in"]}])
    return [r["RegionName"] for r in resp["Regions"]]
