from decimal import Decimal

import pytest

from cloudscope import checks, demo

PASS = {"System": "ok", "Instance": "ok"}
HOURS = range(100, 268)


def classify(cpu=1.0, traffic=0, status=PASS):
    throughput = dict.fromkeys(HOURS, traffic * checks.MIB / 2)
    series = cpu if isinstance(cpu, dict) else dict.fromkeys(HOURS, cpu)
    return checks.instance_check(status, series, throughput, throughput, 268)[0]


def test_demo_invariants():
    for age in range(30):
        rows = demo.scan(age)
        totals = checks.summary(rows)
        assert totals["total"] == len({r["id"] for r in rows}) == demo.TOTAL[-1 - age]
        assert totals["findings"] == demo.FINDINGS[-1 - age]
        assert totals["critical"] == demo.CRITICAL[-1 - age]
    assert checks.summary(demo.scan())["cents"] == 46556


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("2.05", 205),
        ("0.01", 1),
        (Decimal("1.1"), 110),
        ("0.001", None),
        (None, None),
        ("42 USD", None),
        ("NaN", None),
        ("-12", None),
        ("1E300", None),
    ],
)
def test_manual_estimates(raw, expected):
    assert checks.monthly_cents(raw) == expected


def test_idle_requires_all_hours_and_low_network_and_cpu():
    assert classify(4.99, 9.99) == "idle"
    assert classify(5) is None
    assert classify(1, 10) is None
    cpu = dict.fromkeys(HOURS, 1)
    del cpu[210]
    cpu[0] = 0
    assert classify(cpu) == "unknown"
    assert classify(status={}) == "unknown"


@pytest.mark.parametrize("bad", [None, float("nan"), float("inf"), -1, 120])
def test_invalid_cpu_is_not_idle(bad):
    series = dict.fromkeys(HOURS, 0.5)
    series[124] = bad
    assert classify(series) == "unknown"


def test_health_takes_precedence_over_cost():
    assert classify(status={"System": "impaired"}) == "impaired"
    assert classify(99, status={"Instance": "impaired"}) == "impaired"
    assert classify({265: 85, 266: 85, 267: 85}) == "cpu"
    assert classify({265: 85, 266: 85, 267: 84}) == "unknown"
    assert classify({265: 85, 266: 85}) == "unknown"


def test_unused_assets_are_conservative():
    disk = {"VolumeId": "v", "Size": 5, "VolumeType": "gp3", "State": "available"}
    assert checks.volume(disk, "us-east-1")["rule"] == "volume"
    for change in [{"State": "creating"}, {"Attachments": [{}]}]:
        assert checks.volume({**disk, **change}, "us-east-1")["rule"] is None
    ip = {"AllocationId": "a", "PublicIp": "192.0.2.1"}
    assert checks.address(ip, "us-east-1")["rule"] == "address"
    for field in (
        "AssociationId",
        "NetworkInterfaceId",
        "InstanceId",
        "ServiceManaged",
    ):
        assert checks.address({**ip, field: "present"}, "us-east-1")["rule"] is None
