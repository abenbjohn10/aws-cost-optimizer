import logging

import boto3

from . import Finding, is_excluded
from ..pricing import estimate

logger = logging.getLogger(__name__)

EIP_MONTHLY_USD = 3.60


def scan(region: str) -> list:
    ec2 = boto3.client("ec2", region_name=region)
    findings = []

    resp = ec2.describe_addresses()
    for addr in resp.get("Addresses", []):
        if addr.get("AssociationId"):
            continue

        tags = addr.get("Tags", [])
        if is_excluded(tags):
            continue

        alloc_id = addr.get("AllocationId", addr.get("PublicIp", "unknown"))
        public_ip = addr.get("PublicIp", "")
        monthly = estimate("eip", {})

        findings.append(Finding(
            category="unused_eip",
            region=region,
            resource_id=alloc_id,
            resource_arn=f"arn:aws:ec2:{region}::elastic-ip/{alloc_id}",
            monthly_cost_usd=monthly,
            detail={"public_ip": public_ip},
        ))
        logger.info("unused EIP %s (%s) region=%s", alloc_id, public_ip, region)

    return findings
