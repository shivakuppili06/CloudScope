"""Exercise actual boto3 paginators against typed, offline SDK responses."""

import json
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import Mock

import boto3
import pytest
from botocore.stub import Stubber

from cloudscope import aws, scheduled


def client(name):
    return boto3.client(
        name,
        region_name="ap-south-1",
        aws_access_key_id="test",
        aws_secret_access_key="test",
    )


def test_aws_inventory_with_pages_and_incomplete_metrics():
    ec2, cw = client("ec2"), client("cloudwatch")
    status = {"Status": "ok"}
    end = 480000
    with Stubber(ec2) as e, Stubber(cw) as c:
        e.add_response(
            "describe_instance_status",
            {
                "InstanceStatuses": [
                    {
                        "InstanceId": "i-1",
                        "SystemStatus": status,
                        "InstanceStatus": status,
                    },
                    {
                        "InstanceId": "i-2",
                        "SystemStatus": status,
                        "InstanceStatus": status,
                    },
                ]
            },
        )
        e.add_response(
            "describe_instances", {"Reservations": [], "NextToken": "second"}
        )
        e.add_response(
            "describe_instances",
            {
                "Reservations": [
                    {
                        "Instances": [
                            {
                                "InstanceId": "i-1",
                                "InstanceType": "t3.medium",
                                "Tags": [
                                    {"Key": "CloudScopeMonthlyUSD", "Value": "13.68"}
                                ],
                            },
                            {
                                "InstanceId": "i-2",
                                "InstanceType": "t3.medium",
                                "PlatformDetails": "Windows",
                            },
                        ]
                    }
                ]
            },
        )
        timestamps = [
            datetime.fromtimestamp(3600 * (end - h), UTC) for h in range(1, 169)
        ]
        results = [
            {
                "Id": f"m{i}_{n}",
                "Timestamps": timestamps,
                "Values": [2.0] * 168,
                "StatusCode": "PartialData" if i and n == 2 else "Complete",
            }
            for i in range(2)
            for n in range(3)
        ]
        c.add_response("get_metric_data", {"MetricDataResults": results})
        e.add_response(
            "describe_volumes",
            {
                "Volumes": [
                    {
                        "VolumeId": "vol-1",
                        "State": "available",
                        "VolumeType": "gp3",
                        "Size": 20,
                    }
                ]
            },
        )
        e.add_response(
            "describe_addresses",
            {"Addresses": [{"AllocationId": "a", "PublicIp": "192.0.2.5"}]},
        )
        rows = list(aws.inventory(ec2, cw, "ap-south-1", end))
        e.assert_no_pending_responses()
        c.assert_no_pending_responses()
    assert [r["rule"] for r in rows] == ["idle", "unknown", "volume", "address"]
    assert rows[0]["cents"] == 1368
    assert rows[1]["platform"] == "Windows"
    assert rows[2]["cents"] is None


def test_mismatched_identity_never_scans(monkeypatch):
    session = Mock()
    session.client.return_value.get_caller_identity.return_value = {
        "Account": "111111111111"
    }
    monkeypatch.setattr(aws.boto3, "Session", lambda **kwargs: session)
    with pytest.raises(aws.AccountMismatch):
        aws.scan(["ap-south-1"], "222222222222", datetime.now(UTC))
    session.client.assert_called_once_with("sts", config=aws.CONFIG)


def test_schedule_uses_arn_identity_and_omits_names(monkeypatch, capsys):
    fake = Mock(
        return_value=[
            {"name": "private", "id": "i-1", "rule": "impaired", "cents": None}
        ]
    )
    monkeypatch.setattr(scheduled, "scan", fake)
    monkeypatch.setenv("AWS_REGION", "ap-south-1")
    ctx = SimpleNamespace(
        invoked_function_arn="arn:aws:lambda:ap-south-1:123456789012:function:demo"
    )
    totals = scheduled.handler({}, ctx)
    assert totals["critical"] == 1
    assert fake.call_args.args[:2] == (["ap-south-1"], "123456789012")
    logs = capsys.readouterr().out
    assert "private" not in logs
    assert json.loads(logs.splitlines()[0])["id"] == "i-1"
