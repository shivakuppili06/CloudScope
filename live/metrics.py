"""Read only this container's Linux cgroup v2 counters and visible filesystem."""

import shutil
from pathlib import Path


def collect(started, root=Path("/sys/fs/cgroup")):
    def read(name):
        return (root / name).read_text().strip()

    quota, interval = read("cpu.max").split()
    memory_max = read("memory.max")
    if "max" in (quota, memory_max):
        raise ValueError("CloudScope requires finite CPU and memory limits")
    cpu = dict(line.split() for line in read("cpu.stat").splitlines())
    io_bytes = 0
    for line in read("io.stat").splitlines():
        for entry in line.split()[1:]:
            field, _, value = entry.partition("=")
            if field in {"rbytes", "wbytes"}:
                io_bytes += int(value)

    disk = shutil.disk_usage("/")
    return {
        "started_seconds": started,
        "cpu_seconds_total": int(cpu["usage_usec"]) / 1_000_000,
        "cpu_limit_cores": int(quota) / int(interval),
        "memory_bytes": int(read("memory.current")),
        "memory_limit_bytes": int(memory_max),
        "disk_used_bytes": disk.used,
        "disk_total_bytes": disk.total,
        "io_bytes_total": io_bytes,
    }


def exposition(values):
    lines = []
    for key, value in values.items():
        kind = "counter" if key.endswith("_total") else "gauge"
        lines.extend([f"# TYPE cloudscope_{key} {kind}", f"cloudscope_{key} {value}"])
    return "\n".join(lines) + "\n"
