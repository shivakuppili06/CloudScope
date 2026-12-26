"""Optional daily AWS job. Only emit summary counts, rules and resource IDs."""

import json
import os
from datetime import UTC, datetime

from .aws import scan
from .checks import summary


def handler(event, context):
    region = os.environ["AWS_REGION"]
    account = context.invoked_function_arn.split(":")[4]
    rows = scan([region], account, datetime.now(UTC))
    for row in rows:
        if row["rule"]:
            print(json.dumps({"region": region, "id": row["id"], "rule": row["rule"]}))
    totals = summary(rows)
    print(json.dumps({"region": region, **totals}))
    return totals
