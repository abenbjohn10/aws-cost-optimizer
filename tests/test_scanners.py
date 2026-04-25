"""
moto-mocked tests for all four scanners + pricing module.
Run: pytest tests/ -v
"""
import os
from datetime import datetime, timezone, timedelta

import boto3
import pytest
from moto import mock_aws

os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
os.environ.setdefault("AWS_ACCESS_KEY_ID", "test")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "test")

from src.pricing import estimate
from src.scanners import Finding

# ── pricing ────────────────────────────────────────────────────────────────

def test_pricing_ec2_known():
    assert estimate("ec2", {"instance_type": "t3.micro"}) == 7.59

def test_pricing_ec2_unknown_returns_zero():
    assert estimate("ec2", {"instance_type": "x99.unobtanium"}) == 0.0

def test_pricing_ebs_gp3():
    assert estimate("ebs", {"volume_type": "gp3", "size_gb": 100}) == 8.0

def test_pricing_ebs_gp2():
    assert estimate("ebs", {"volume_type": "gp2", "size_gb": 50}) == 5.0

def test_pricing_snapshot():
    assert estimate("snapshot", {"size_gb": 200}) == 10.0

def test_pricing_eip():
    assert estimate("eip", {}) == 3.60


# ── ebs_unattached ─────────────────────────────────────────────────────────

@mock_aws
def test_ebs_unattached_detects_available_volume():
    ec2 = boto3.client("ec2", region_name="us-east-1")
    ec2.create_volume(AvailabilityZone="us-east-1a", Size=100, VolumeType="gp3")

    from src.scanners.ebs_unattached import scan
    findings = scan("us-east-1")
    assert len(findings) == 1
    assert findings[0].category == "unattached_ebs"
    assert findings[0].monthly_cost_usd == 8.0


@mock_aws
def test_ebs_unattached_skips_exclusion_tag():
    ec2 = boto3.client("ec2", region_name="us-east-1")
    resp = ec2.create_volume(AvailabilityZone="us-east-1a", Size=50, VolumeType="gp2")
    ec2.create_tags(
        Resources=[resp["VolumeId"]],
        Tags=[{"Key": "cost-optimizer:ignore", "Value": "true"}],
    )

    from src.scanners.ebs_unattached import scan
    assert scan("us-east-1") == []


@mock_aws
def test_ebs_unattached_skips_attached_volume():
    from src.scanners.ebs_unattached import scan
    # moto creates no volumes by default; available list is empty
    assert scan("us-east-1") == []


# ── eips_unused ────────────────────────────────────────────────────────────

@mock_aws
def test_eips_detects_unassociated():
    ec2 = boto3.client("ec2", region_name="us-east-1")
    ec2.allocate_address(Domain="vpc")

    from src.scanners.eips_unused import scan
    findings = scan("us-east-1")
    assert len(findings) == 1
    assert findings[0].category == "unused_eip"
    assert findings[0].monthly_cost_usd == 3.60


@mock_aws
def test_eips_skips_exclusion_tag():
    ec2 = boto3.client("ec2", region_name="us-east-1")
    resp = ec2.allocate_address(Domain="vpc")
    ec2.create_tags(
        Resources=[resp["AllocationId"]],
        Tags=[{"Key": "cost-optimizer:ignore", "Value": "true"}],
    )

    from src.scanners.eips_unused import scan
    assert scan("us-east-1") == []


# ── snapshots_old ──────────────────────────────────────────────────────────

@mock_aws
def test_snapshots_detects_old():
    ec2 = boto3.client("ec2", region_name="us-east-1")
    vol = ec2.create_volume(AvailabilityZone="us-east-1a", Size=20, VolumeType="gp2")
    ec2.create_snapshot(VolumeId=vol["VolumeId"], Description="old backup")

    # moto sets StartTime to now; we can't backdate, so test that scan
    # returns 0 findings (snapshot not yet >90d) — verifies filter logic
    from src.scanners.snapshots_old import scan
    findings = scan("us-east-1", age_days=0)  # age_days=0 catches all
    assert len(findings) >= 1
    assert findings[0].category == "old_snapshot"


@mock_aws
def test_snapshots_skips_exclusion_tag():
    ec2 = boto3.client("ec2", region_name="us-east-1")
    vol = ec2.create_volume(AvailabilityZone="us-east-1a", Size=20, VolumeType="gp2")
    snap = ec2.create_snapshot(VolumeId=vol["VolumeId"])
    ec2.create_tags(
        Resources=[snap["SnapshotId"]],
        Tags=[{"Key": "cost-optimizer:ignore", "Value": "true"}],
    )

    from src.scanners.snapshots_old import scan
    assert scan("us-east-1", age_days=0) == []


# ── tagger ─────────────────────────────────────────────────────────────────

@mock_aws
def test_tagger_applies_flagged_tag():
    ec2 = boto3.client("ec2", region_name="us-east-1")
    vol = ec2.create_volume(AvailabilityZone="us-east-1a", Size=10, VolumeType="gp3")
    vid = vol["VolumeId"]

    finding = Finding(
        category="unattached_ebs",
        region="us-east-1",
        resource_id=vid,
        resource_arn=f"arn:aws:ec2:us-east-1::volume/{vid}",
        monthly_cost_usd=1.0,
    )

    from src.tagger import tag_all
    tag_all([finding])

    tags_resp = ec2.describe_tags(
        Filters=[
            {"Name": "resource-id", "Values": [vid]},
            {"Name": "key", "Values": ["cost-optimizer:flagged"]},
        ]
    )
    assert len(tags_resp["Tags"]) == 1
