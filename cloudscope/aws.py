"""AWS read adapter used by the dashboard and the scheduled function."""

from datetime import UTC, datetime

import boto3
from botocore.config import Config

from .checks import HOURS, address, instance_check, resource, volume

METRICS = (("CPUUtilization", "Average"), ("NetworkIn", "Sum"), ("NetworkOut", "Sum"))
CONFIG = Config(connect_timeout=4, read_timeout=15, retries={"total_max_attempts": 3})


def pages(client, operation, key, **kwargs):
    for page in client.get_paginator(operation).paginate(**kwargs):
        yield from page[key]


def metrics(client, batch, end):
    queries = []
    for index, item in enumerate(batch):
        for number, (name, stat) in enumerate(METRICS):
            queries.append(
                {
                    "Id": f"m{index}_{number}",
                    "MetricStat": {
                        "Metric": {
                            "Namespace": "AWS/EC2",
                            "MetricName": name,
                            "Dimensions": [
                                {"Name": "InstanceId", "Value": item["InstanceId"]}
                            ],
                        },
                        "Period": 3600,
                        "Stat": stat,
                    },
                }
            )
    series = {q["Id"]: {} for q in queries}
    invalid = set()
    for result in pages(
        client,
        "get_metric_data",
        "MetricDataResults",
        MetricDataQueries=queries,
        StartTime=datetime.fromtimestamp((end - HOURS) * 3600, UTC),
        EndTime=datetime.fromtimestamp(end * 3600, UTC),
    ):
        key = result["Id"]
        if result["StatusCode"] != "Complete":
            invalid.add(key)
        for timestamp, value in zip(
            result.get("Timestamps", []), result.get("Values", [])
        ):
            series[key][int(timestamp.timestamp() // 3600)] = value
    for key in invalid:
        series[key].clear()
    return series


def inventory(ec2, cloudwatch, region, end):
    statuses = {
        s["InstanceId"]: {
            k: s.get(k + "Status", {}).get("Status") for k in ("System", "Instance")
        }
        for s in pages(ec2, "describe_instance_status", "InstanceStatuses")
    }
    reservations = pages(
        ec2,
        "describe_instances",
        "Reservations",
        Filters=[{"Name": "instance-state-name", "Values": ["running"]}],
    )
    instances = [i for reservation in reservations for i in reservation["Instances"]]
    # 100 instances x 3 metrics x 168 hourly buckets per request.
    for offset in range(0, len(instances), 100):
        batch = instances[offset : offset + 100]
        series = metrics(cloudwatch, batch, end)
        for index, item in enumerate(batch):
            data = [series[f"m{index}_{n}"] for n in range(len(METRICS))]
            rule, evidence = instance_check(
                statuses.get(item["InstanceId"], {}), *data, end
            )
            platform = item.get("PlatformDetails") or item.get("Platform", "Linux/UNIX")
            yield resource(
                item, region, "EC2", item["InstanceType"], rule, evidence, platform
            )
    for item in pages(ec2, "describe_volumes", "Volumes"):
        yield volume(item, region)
    for item in ec2.describe_addresses()["Addresses"]:
        yield address(item, region)


class AccountMismatch(Exception):
    pass


def scan(regions, account, now):
    session = boto3.Session(region_name=regions[0])
    if session.client("sts", config=CONFIG).get_caller_identity()["Account"] != account:
        raise AccountMismatch()
    rows = []
    for region in regions:
        ec2 = session.client("ec2", region_name=region, config=CONFIG)
        cw = session.client("cloudwatch", region_name=region, config=CONFIG)
        rows.extend(inventory(ec2, cw, region, int(now.timestamp() // 3600)))
    return rows
