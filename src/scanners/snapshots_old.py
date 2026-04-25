import logging
from datetime import datetime, timezone, timedelta

import boto3

from . import Finding, is_excluded
from ..pricing import estimate

logger = logging.getLogger(__name__)

AGE_DAYS = 90


def scan(region: str, age_days: int = AGE_DAYS) -> list:
    ec2 = boto3.client("ec2", region_name=region)
    findings = []
    cutoff = datetime.now(timezone.utc) - timedelta(days=age_days)

    ami_snapshot_ids = _get_ami_snapshot_ids(ec2)

    paginator = ec2.get_paginator("describe_snapshots")
    pages = paginator.paginate(OwnerIds=["self"])

    for page in pages:
        for snap in page["Snapshots"]:
            sid = snap["SnapshotId"]
            tags = snap.get("Tags", [])

            if is_excluded(tags):
                continue
            if snap["StartTime"] >= cutoff:
                continue
            if sid in ami_snapshot_ids:
                continue
            desc = snap.get("Description", "")
            if desc.startswith("Created by CreateImage") or desc.startswith("Auto-created snapshot for AMI"):
                continue

            size_gb = snap["VolumeSize"]
            monthly = estimate("snapshot", {"size_gb": size_gb})
            age_days_actual = (datetime.now(timezone.utc) - snap["StartTime"]).days

            findings.append(Finding(
                category="old_snapshot",
                region=region,
                resource_id=sid,
                resource_arn=f"arn:aws:ec2:{region}::snapshot/{sid}",
                monthly_cost_usd=monthly,
                detail={
                    "size_gb": size_gb,
                    "age_days": age_days_actual,
                    "description": snap.get("Description", "")[:80],
                    "start_time": snap["StartTime"].isoformat(),
                },
            ))
            logger.info("old snapshot %s region=%s age=%dd size=%dGB", sid, region, age_days_actual, size_gb)

    return findings


def _get_ami_snapshot_ids(ec2) -> set:
    ids = set()
    paginator = ec2.get_paginator("describe_images")
    for page in paginator.paginate(Owners=["self"]):
        for image in page["Images"]:
            for bdm in image.get("BlockDeviceMappings", []):
                ebs = bdm.get("Ebs", {})
                if "SnapshotId" in ebs:
                    ids.add(ebs["SnapshotId"])
    return ids
