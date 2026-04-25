import logging

logger = logging.getLogger(__name__)

# Monthly on-demand prices (us-east-1 baseline, Linux, approximate)
EC2_MONTHLY = {
    "t2.micro": 8.47,    "t2.small": 16.94,   "t2.medium": 33.89,  "t2.large": 67.78,
    "t3.micro": 7.59,    "t3.small": 15.18,   "t3.medium": 30.37,  "t3.large": 60.74,
    "t3.xlarge": 121.47, "t3.2xlarge": 242.94,
    "t3a.micro": 6.83,   "t3a.small": 13.65,  "t3a.medium": 27.30, "t3a.large": 54.60,
    "m5.large": 69.12,   "m5.xlarge": 138.24, "m5.2xlarge": 276.48,"m5.4xlarge": 552.96,
    "m5a.large": 62.05,  "m5a.xlarge": 124.10,"m5a.2xlarge": 248.20,
    "m6i.large": 70.08,  "m6i.xlarge": 140.16,"m6i.2xlarge": 280.32,
    "m6a.large": 62.93,  "m6a.xlarge": 125.86,
    "c5.large": 62.05,   "c5.xlarge": 124.10, "c5.2xlarge": 248.20,
    "c6i.large": 62.05,  "c6i.xlarge": 124.10,
    "r5.large": 90.52,   "r5.xlarge": 181.04, "r5.2xlarge": 362.08,
    "r6i.large": 91.98,  "r6i.xlarge": 183.96,
}

# EBS per GB-month
EBS_GB_MONTHLY = {
    "gp3": 0.08,
    "gp2": 0.10,
    "io1": 0.125,
    "io2": 0.125,
    "st1": 0.045,
    "sc1": 0.015,
    "standard": 0.05,
}

SNAPSHOT_GB_MONTHLY = 0.05
EIP_MONTHLY = 3.60


def estimate(category: str, meta: dict) -> float:
    if category == "ec2":
        itype = meta.get("instance_type", "")
        price = EC2_MONTHLY.get(itype)
        if price is None:
            logger.warning("unknown EC2 type %s — monthly cost set to 0", itype)
            return 0.0
        return price

    if category == "ebs":
        vol_type = meta.get("volume_type", "gp2")
        size_gb = meta.get("size_gb", 0)
        rate = EBS_GB_MONTHLY.get(vol_type, EBS_GB_MONTHLY["gp2"])
        return round(rate * size_gb, 2)

    if category == "snapshot":
        size_gb = meta.get("size_gb", 0)
        return round(SNAPSHOT_GB_MONTHLY * size_gb, 2)

    if category == "eip":
        return EIP_MONTHLY

    logger.warning("unknown pricing category %s", category)
    return 0.0
