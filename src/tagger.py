import logging
from collections import defaultdict
from datetime import datetime, timezone

import boto3

logger = logging.getLogger(__name__)

FLAGGED_TAG_KEY = "cost-optimizer:flagged"


def tag_all(findings: list) -> None:
    by_region = defaultdict(list)
    for f in findings:
        by_region[f.region].append(f.resource_id)

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    for region, resource_ids in by_region.items():
        ec2 = boto3.client("ec2", region_name=region)
        # batch in chunks of 1000 (AWS limit)
        for chunk in _chunks(resource_ids, 1000):
            try:
                ec2.create_tags(
                    Resources=chunk,
                    Tags=[{"Key": FLAGGED_TAG_KEY, "Value": today}],
                )
                logger.info("tagged %d resources in %s with %s=%s", len(chunk), region, FLAGGED_TAG_KEY, today)
            except Exception as exc:
                logger.error("tag failed region=%s: %s", region, exc)


def _chunks(lst: list, n: int):
    for i in range(0, len(lst), n):
        yield lst[i : i + n]
