import json
import logging
import urllib.request
import urllib.error
from datetime import datetime, timezone
from collections import defaultdict

logger = logging.getLogger(__name__)

CATEGORY_LABELS = {
    "idle_ec2": ":computer: Idle EC2 Instances",
    "unattached_ebs": ":file_folder: Unattached EBS Volumes",
    "old_snapshot": ":camera_with_flash: Old Snapshots (>90d)",
    "unused_eip": ":globe_with_meridians: Unused Elastic IPs",
}


def post_report(webhook_url: str, findings: list, account_id: str = "") -> None:
    if not findings:
        _post(webhook_url, _empty_message(account_id))
        return

    total = sum(f.monthly_cost_usd for f in findings)
    by_category = defaultdict(list)
    for f in findings:
        by_category[f.category].append(f)

    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": f":moneybag: AWS Cost Report — ${total:,.2f}/mo waste flagged ({len(findings)} resources)",
            },
        },
        {"type": "divider"},
    ]

    for category, cat_findings in sorted(by_category.items()):
        cat_total = sum(f.monthly_cost_usd for f in cat_findings)
        label = CATEGORY_LABELS.get(category, category)
        lines = [f"*{label}* — {len(cat_findings)} resources · ${cat_total:,.2f}/mo"]

        for f in sorted(cat_findings, key=lambda x: -x.monthly_cost_usd)[:10]:
            line = f"  • `{f.resource_id}` ({f.region}) — ${f.monthly_cost_usd:.2f}/mo"
            detail_str = _format_detail(f.category, f.detail)
            if detail_str:
                line += f" | {detail_str}"
            lines.append(line)

        if len(cat_findings) > 10:
            lines.append(f"  _...and {len(cat_findings) - 10} more_")

        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": "\n".join(lines)},
        })

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    footer = f"Scanned {ts}"
    if account_id:
        footer += f" · Account `{account_id}`"
    footer += "\nTag `cost-optimizer:ignore=true` on any resource to exclude it."

    blocks.append({"type": "divider"})
    blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": footer}})

    _post(webhook_url, {"blocks": blocks})


def _empty_message(account_id: str) -> dict:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    text = f":white_check_mark: No waste found in your AWS account{' (`' + account_id + '`)' if account_id else ''} as of {ts}."
    return {"text": text}


def _format_detail(category: str, detail: dict) -> str:
    if category == "idle_ec2":
        return f"{detail.get('instance_type')} · avg CPU {detail.get('avg_cpu_pct')}%"
    if category == "unattached_ebs":
        return f"{detail.get('volume_type')} {detail.get('size_gb')}GB"
    if category == "old_snapshot":
        return f"{detail.get('size_gb')}GB · {detail.get('age_days')}d old"
    if category == "unused_eip":
        return detail.get("public_ip", "")
    return ""


def _post(webhook_url: str, payload: dict) -> None:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        webhook_url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status == 200:
                    logger.info("Slack posted OK")
                    return
                logger.warning("Slack HTTP %d attempt %d", resp.status, attempt + 1)
        except urllib.error.URLError as exc:
            logger.warning("Slack post error attempt %d: %s", attempt + 1, exc)
    logger.error("Slack delivery failed after 3 attempts")
