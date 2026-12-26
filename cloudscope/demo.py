"""A reproducible sandbox. Synthetic observations go through the same checks as AWS."""

from .checks import HOURS, MIB, address, instance_check, resource, volume

REGIONS = ("us-east-1", "ap-south-1", "eu-west-1")
SCENARIOS = {
    "baseline": "Baseline",
    "recovered": "Service recovery",
    "optimized": "After cleanup",
}
# Aligned arrays from oldest to newest. Repeating a scan today is idempotent.
FINDINGS = (
    12,
    14,
    12,
    10,
    13,
    17,
    14,
    16,
    11,
    9,
    13,
    10,
    15,
    14,
    18,
    15,
    11,
    14,
    13,
    17,
    20,
    16,
    18,
    14,
    12,
    16,
    19,
    15,
    14,
    18,
)
CRITICAL = (
    2,
    3,
    1,
    1,
    2,
    4,
    2,
    3,
    2,
    1,
    2,
    1,
    3,
    3,
    4,
    2,
    2,
    3,
    2,
    4,
    5,
    3,
    4,
    2,
    1,
    3,
    3,
    2,
    1,
    2,
)
TOTAL = (
    98,
    97,
    99,
    97,
    100,
    102,
    102,
    103,
    106,
    103,
    107,
    110,
    108,
    112,
    112,
    111,
    110,
    114,
    116,
    114,
    118,
    120,
    118,
    122,
    121,
    125,
    123,
    126,
    125,
    128,
)
NAMES = (
    "payments-api-01",
    "orders-worker-02",
    "prod-web-03",
    "analytics-db-01",
    "checkout-api-02",
    "staging-app-01",
    "dev-runner-03",
    "qa-worker-01",
    "demo-web-02",
    "backup-proxy-01",
    "test-api-04",
)
TYPES = (
    ("m5.large", "70.08"),
    ("t3.medium", "30.37"),
    ("t3.large", "60.74"),
    ("t3.small", "15.18"),
    ("m5.xlarge", "140.16"),
)


def tags(name, usd):
    return [
        {"Key": "Name", "Value": name},
        {"Key": "CloudScopeMonthlyUSD", "Value": usd},
    ]


def scan(days_ago=0, scenario="baseline"):
    day = -1 - days_ago
    failed = CRITICAL[day]
    remaining = FINDINGS[day] - failed
    hot = min(3, remaining // 4)
    detached = remaining // 4
    unused = remaining // 5
    idle = remaining - hot - detached - unused
    rows = []
    network = dict.fromkeys(range(HOURS), MIB)
    for index in range(TOTAL[day] - 56):
        name = NAMES[index] if index < len(NAMES) else f"app-node-{index + 1:02}"
        spec, usd = TYPES[index % len(TYPES)]
        item = {"InstanceId": f"i-{index + 512:017x}", "Tags": tags(name, usd)}
        status = {"Instance": "ok", "System": "ok"}
        cpu = 24 + index % 40
        if scenario == "optimized" and failed + hot <= index < failed + hot + idle:
            continue
        if index < failed and scenario == "baseline":
            status["System" if index % 2 == 0 else "Instance"] = "impaired"
        elif index < failed + hot and scenario == "baseline":
            cpu = 87 + index
        elif failed + hot <= index < failed + hot + idle:
            cpu = 1 + index / 10
        check, evidence = instance_check(
            status, dict.fromkeys(range(HOURS), cpu), network, network, HOURS
        )
        platform = "Windows" if index % 5 == 1 else "Linux/UNIX"
        rows.append(
            resource(item, REGIONS[index % 3], "EC2", spec, check, evidence, platform)
        )
    for index in range(42):
        if scenario == "optimized" and index < detached:
            continue
        size = (500, 200, 100, 50)[index % 4]
        item = {
            "VolumeId": f"vol-{index + 512:017x}",
            "Size": size,
            "VolumeType": "gp3",
            "State": "available" if index < detached else "in-use",
            "Attachments": []
            if index < detached
            else [{"InstanceId": f"i-{index % 24 + 530:017x}"}],
            "Tags": tags(f"data-volume-{index + 1:02}", f"{size * 0.08:.2f}"),
        }
        rows.append(volume(item, REGIONS[index % 3]))
    for index in range(14):
        if scenario == "optimized" and index < unused:
            continue
        item = {
            "AllocationId": f"eipalloc-{index + 512:017x}",
            "PublicIp": f"192.0.2.{index + 1}",
            "Tags": tags(f"gateway-ip-{index + 1:02}", "3.65"),
        }
        if index >= unused:
            item["AssociationId"] = f"eipassoc-{index:017x}"
        rows.append(address(item, REGIONS[index % 3]))
    return rows
