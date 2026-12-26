"""Shared decision rules. Each resource gets one highest-priority finding."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from math import isfinite


@dataclass(frozen=True)
class Check:
    title: str
    severity: str
    steps: tuple[str, ...]


CHECKS = {
    "impaired": Check(
        "EC2 status check failed",
        "Critical",
        (
            "Confirm impact with the service owner. Check load balancer targets and healthy replicas.",
            "For a system failure, review AWS Health and host recovery options. For an instance failure, inspect guest logs and disk space.",
            "Follow the incident runbook for approved failover. Verify both status checks and application traffic afterward.",
        ),
    ),
    "cpu": Check(
        "High CPU utilization",
        "High",
        (
            "Compare the last three hours of CPU with traffic, latency and recent deployments.",
            "Identify the busiest processes. Check whether retries or scheduled jobs explain the load.",
            "Review scaling policies with the service owner and verify latency after any approved change.",
        ),
    ),
    "idle": Check(
        "Idle EC2 instance",
        "Medium",
        (
            "Confirm the owner and review memory, disk activity, scheduled jobs and standby requirements.",
            "Check commitments and dependencies before proposing a smaller instance or a stop schedule.",
            "Agree on a rollback plan and monitor service health after the approved change.",
        ),
    ),
    "volume": Check(
        "Unattached EBS volume",
        "Medium",
        (
            "Check the last attachment and the owner’s backup and retention requirements.",
            "Confirm that the volume is not part of a migration or recovery plan.",
            "Verify a restorable backup and request owner approval before proposing removal.",
        ),
    ),
    "address": Check(
        "Unused Elastic IP",
        "Low",
        (
            "Review DNS records, allowlists and any planned failover that might depend on this address.",
            "Confirm with the network owner that no service needs this allocation.",
            "Request approval before release. The same address may be unavailable later.",
        ),
    ),
    "unknown": Check(
        "Incomplete monitoring data",
        "Low",
        (
            "Check the instance launch time and EC2 status checks. A new instance may still be initializing.",
            "Verify CloudWatch permissions and check for gaps in CPU and network data.",
            "Scan again once seven days of hourly data are available. No savings are counted for this instance.",
        ),
    ),
}

HOURS = 7 * 24
MIB = 1024 * 1024
COST_CHECKS = {"idle", "volume", "address"}


def monthly_cents(raw):
    """Only count explicit, positive USD estimates with at most two decimal places."""
    try:
        value = Decimal(str(raw))
        if (
            value.is_finite()
            and 0 < value <= 10_000_000
            and value.as_tuple().exponent >= -2
        ):
            return int(value * 100)
    except InvalidOperation:
        pass
    return None


def instance_check(status, cpu, inbound, outbound, end):
    """Series are keyed by UTC hour. The end of the observation window is exclusive."""
    failed = [key for key in ("System", "Instance") if status.get(key) == "impaired"]
    if failed:
        return "impaired", f"{' and '.join(failed)} status check reported impaired."

    def valid(value):
        return isinstance(value, (float, int)) and isfinite(value) and value >= 0

    recent = [cpu.get(h) for h in range(end - 3, end)]
    if all(valid(value) and 85 <= value <= 100 for value in recent):
        return (
            "cpu",
            f"Average CPU was {min(recent):.1f}% or higher in each of the last 3 complete hours.",
        )
    if any(status.get(key) != "ok" for key in ("System", "Instance")):
        return "unknown", "Both EC2 status checks have not reported a passing result."
    window = range(end - HOURS, end)
    covered = [
        h
        for h in window
        if valid(cpu.get(h))
        and cpu[h] <= 100
        and valid(inbound.get(h))
        and valid(outbound.get(h))
    ]
    if len(covered) != HOURS:
        return (
            "unknown",
            f"{len(covered)} of {HOURS} hours have CPU and both network metrics.",
        )
    peak = max(cpu[h] for h in covered)
    traffic = max(inbound[h] + outbound[h] for h in covered) / MIB
    if peak < 5 and traffic < 10:
        return (
            "idle",
            f"7-day peak hourly CPU was {peak:.1f}%. Combined traffic stayed below 10 MiB per hour.",
        )
    return None, f"Status checks passed. Peak hourly CPU over 7 days was {peak:.1f}%."


def resource(item, region, service, spec, rule, evidence, platform=""):
    tags = {tag["Key"]: tag.get("Value", "") for tag in item.get("Tags", [])}
    key = {"EC2": "InstanceId", "EBS": "VolumeId", "Elastic IP": "AllocationId"}[
        service
    ]
    return {
        "id": item[key],
        "name": tags.get("Name") or item[key],
        "region": region,
        "service": service,
        "spec": spec,
        "platform": platform,
        "rule": rule,
        "evidence": evidence,
        "cents": monthly_cents(tags.get("CloudScopeMonthlyUSD"))
        if rule in COST_CHECKS
        else None,
    }


def volume(item, region):
    unused = item["State"] == "available" and not item.get("Attachments")
    spec = f"{item['Size']} GiB · {item['VolumeType']}"
    return resource(
        item,
        region,
        "EBS",
        spec,
        "volume" if unused else None,
        f"{spec} volume is {item['State']}. Attachments: {len(item.get('Attachments', []))}.",
    )


def address(item, region):
    unused = not any(
        item.get(k)
        for k in ("AssociationId", "NetworkInterfaceId", "InstanceId", "ServiceManaged")
    )
    return resource(
        item,
        region,
        "Elastic IP",
        item["PublicIp"],
        "address" if unused else None,
        "No association or network interface found."
        if unused
        else "Associated or service-managed address.",
    )


def summary(rows):
    return {
        "total": len(rows),
        "findings": sum(bool(r["rule"]) for r in rows),
        "critical": sum(r["rule"] == "impaired" for r in rows),
        "cents": sum(r["cents"] or 0 for r in rows),
        "missing": sum(r["rule"] in COST_CHECKS and r["cents"] is None for r in rows),
    }
