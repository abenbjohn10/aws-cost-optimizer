import logging

import boto3

from . import Finding, is_excluded
from ..pricing import estimate

logger = logging.getLogger(__name__)


def scan(region: str) -> list:
    ec2 = boto3.client("ec2", region_name=region)
    findings = []

    paginator = ec2.get_paginator("describe_volumes")
    pages = paginator.paginate(Filters=[{"Name": "status", "Values": ["available"]}])

    for page in pages:
        for vol in page["Volumes"]:
            vid = vol["VolumeId"]
            tags = vol.get("Tags", [])

            if is_excluded(tags):
                continue

            size_gb = vol["Size"]
            vol_type = vol["VolumeType"]
            monthly = estimate("ebs", {"volume_type": vol_type, "size_gb": size_gb})

            findings.append(Finding(
                category="unattached_ebs",
                region=region,
                resource_id=vid,
                resource_arn=f"arn:aws:ec2:{region}::volume/{vid}",
                monthly_cost_usd=monthly,
                detail={
                    "size_gb": size_gb,
                    "volume_type": vol_type,
                    "create_time": vol["CreateTime"].isoformat(),
                },
            ))
            logger.info("unattached EBS %s region=%s size=%dGB type=%s", vid, region, size_gb, vol_type)

    return findings
