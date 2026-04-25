import logging
from datetime import datetime, timezone, timedelta

import boto3

from . import Finding, is_excluded
from ..pricing import estimate

logger = logging.getLogger(__name__)

LOOKBACK_DAYS = 14
CPU_THRESHOLD = 5.0


def scan(region: str, cpu_threshold: float = CPU_THRESHOLD, lookback_days: int = LOOKBACK_DAYS) -> list:
    ec2 = boto3.client("ec2", region_name=region)
    cw = boto3.client("cloudwatch", region_name=region)
    findings = []

    paginator = ec2.get_paginator("describe_instances")
    pages = paginator.paginate(Filters=[{"Name": "instance-state-name", "Values": ["running"]}])

    for page in pages:
        for reservation in page["Reservations"]:
            for inst in reservation["Instances"]:
                iid = inst["InstanceId"]
                tags = inst.get("Tags", [])

                if is_excluded(tags):
                    continue

                avg_cpu = _get_avg_cpu(cw, iid, lookback_days)
                if avg_cpu is None or avg_cpu >= cpu_threshold:
                    continue

                itype = inst["InstanceType"]
                az = inst["Placement"]["AvailabilityZone"]
                name = _get_name(tags)
                monthly = estimate("ec2", {"instance_type": itype, "region": region})

                findings.append(Finding(
                    category="idle_ec2",
                    region=region,
                    resource_id=iid,
                    resource_arn=f"arn:aws:ec2:{region}:{inst.get('OwnerId','')}:instance/{iid}",
                    monthly_cost_usd=monthly,
                    detail={
                        "instance_type": itype,
                        "avg_cpu_pct": round(avg_cpu, 2),
                        "az": az,
                        "name": name,
                    },
                ))
                logger.info("idle EC2 %s region=%s avg_cpu=%.1f%%", iid, region, avg_cpu)

    return findings


def _get_avg_cpu(cw, instance_id: str, lookback_days: int) -> float | None:
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=lookback_days)

    resp = cw.get_metric_statistics(
        Namespace="AWS/EC2",
        MetricName="CPUUtilization",
        Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
        StartTime=start,
        EndTime=end,
        Period=86400,
        Statistics=["Average"],
    )
    points = resp.get("Datapoints", [])
    if not points:
        return None
    return sum(p["Average"] for p in points) / len(points)


def _get_name(tags: list) -> str:
    for t in tags:
        if t.get("Key") == "Name":
            return t.get("Value", "")
    return ""
