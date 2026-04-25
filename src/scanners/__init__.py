from dataclasses import dataclass, field


@dataclass
class Finding:
    category: str
    region: str
    resource_id: str
    resource_arn: str
    monthly_cost_usd: float
    detail: dict = field(default_factory=dict)


EXCLUSION_TAG_KEY = "cost-optimizer:ignore"
EXCLUSION_TAG_VALUE = "true"


def is_excluded(tags: list) -> bool:
    for t in tags or []:
        if t.get("Key") == EXCLUSION_TAG_KEY and t.get("Value") == EXCLUSION_TAG_VALUE:
            return True
    return False
