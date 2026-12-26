"""Query only the local Prometheus server. No arbitrary query or target input."""

import json
import math
import time
from urllib.parse import urlencode
from urllib.request import ProxyHandler, build_opener

LOCAL = build_opener(ProxyHandler({}))
SERVICES = ("console", "worker")
WINDOWS = {300: 2, 900: 6, 3600: 20, 86400: 300}
METRICS = {
    "cpu": "cloudscope_cpu_percent",
    "memory": "cloudscope_memory_percent",
    "io": "cloudscope_io_bytes_per_second",
    "disk": "cloudscope_disk_percent",
    "started": "cloudscope_started_seconds",
    "memory_bytes": "cloudscope_memory_bytes",
    "memory_limit": "cloudscope_memory_limit_bytes",
    "disk_total": "cloudscope_disk_total_bytes",
    "disk_used": "cloudscope_disk_used_bytes",
    "up": "up",
}


def prometheus(path, **params):
    url = "http://prometheus:9090/api/v1/" + path + "?" + urlencode(params)
    with LOCAL.open(url, timeout=3) as response:
        body = json.load(response)
    if body["status"] != "success":
        raise ValueError("Metrics unavailable")
    return body["data"]


def number(value):
    n = float(value)
    return n if math.isfinite(n) else None


def snapshot(window, chart, now=None):
    step = WINDOWS[window]
    now = int(time.time()) if now is None else now
    names = "|".join(METRICS.values())
    query = f'{{job="cloudscope",__name__=~"{names}"}}'
    samples = prometheus("query", query=query, time=now)["result"]
    services = {name: {"name": name, "up": None} for name in SERVICES}
    keys = {value: key for key, value in METRICS.items()}
    for item in samples:
        service = item["metric"]["service"]
        key = keys[item["metric"]["__name__"]]
        services[service][key] = number(item["value"][1])
    # The percentage is relative to observed scrapes. Unobserved time is unknown.
    up = 'up{job="cloudscope"}'
    for field, expr in [
        ("last", f"timestamp({up})"),
        ("availability", f"100 * avg_over_time({up}[{window}s])"),
        ("samples", f"count_over_time({up}[{window}s])"),
    ]:
        for item in prometheus("query", query=expr, time=now)["result"]:
            services[item["metric"]["service"]][field] = number(item["value"][1])
    for row in services.values():
        if row.get("last") is None or not 0 <= now - row["last"] <= 8:
            row["up"] = None
        if row["up"] != 1:
            for key in METRICS.keys() - {"up"}:
                row.pop(key, None)
    end = now - now % step
    series = prometheus(
        "query_range",
        query=METRICS[chart] + ' and on(service) (up{job="cloudscope"} == 1)',
        start=end - window,
        end=end,
        step=step,
    )["result"]
    history = {
        item["metric"]["service"]: [[t, number(v)] for t, v in item["values"]]
        for item in series
    }
    alerts = [
        {
            "name": item["labels"]["alertname"],
            "service": item["labels"].get("service", "filesystem"),
            "state": item["state"],
            "summary": item["annotations"]["summary"],
        }
        for item in prometheus("alerts")["alerts"]
    ]
    return {
        "time": now,
        "end": end,
        "step": step,
        "window": window,
        "chart": chart,
        "services": list(services.values()),
        "history": history,
        "alerts": alerts,
    }
