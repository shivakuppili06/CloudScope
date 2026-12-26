"""Project-specific checks for the worker and AWS inventory policy."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
READS = {
    "ec2:DescribeInstances",
    "ec2:DescribeInstanceStatus",
    "ec2:DescribeVolumes",
    "ec2:DescribeAddresses",
    "cloudwatch:GetMetricData",
}


def validate(manifest, policy):
    pod = manifest["spec"]["template"]["spec"]
    sc = pod["securityContext"]
    (worker,) = pod["containers"]
    guard = worker["securityContext"]
    (statement,) = policy["Statement"]
    checks = {
        "reader permissions": statement
        == {"Effect": "Allow", "Resource": "*", "Action": statement.get("Action")}
        and set(statement["Action"]) == READS,
        "worker identity": sc.get("runAsNonRoot") is True
        and sc.get("runAsUser") == 10001
        and guard.get("runAsUser", 10001) == 10001
        and guard.get("runAsNonRoot", True) is True,
        "service token": pod.get("automountServiceAccountToken") is False,
        "pod isolation": not any(
            pod.get(k) for k in ("hostNetwork", "hostPID", "hostIPC", "initContainers")
        )
        and pod.get("volumes")
        == [{"name": "scratch", "emptyDir": {"sizeLimit": "16Mi"}}]
        and not worker.get("ports"),
        "seccomp": sc.get("seccompProfile") == {"type": "RuntimeDefault"}
        and "seccompProfile" not in guard,
        "privileges": guard.get("allowPrivilegeEscalation") is False
        and not guard.get("privileged")
        and guard.get("capabilities") == {"drop": ["ALL"]},
        "read-only root": guard.get("readOnlyRootFilesystem") is True,
        "local image": worker.get("imagePullPolicy") == "Never"
        and worker["image"] == "cloudscope-worker:local",
        "resource limits": worker["resources"]["limits"]
        == {"cpu": "500m", "memory": "128Mi"},
        "health probes": all(
            worker[k]["httpGet"]["path"] == "/healthz"
            for k in ("readinessProbe", "livenessProbe")
        ),
    }
    failures = [key for key, ok in checks.items() if not ok]
    if failures:
        raise ValueError("Unsafe configuration: " + ", ".join(failures))
    return list(checks)


def scan():
    manifest = json.loads((ROOT / "k8s/worker.json").read_text())
    policy = json.loads((ROOT / "infra/read-policy.json").read_text())
    return manifest, validate(manifest, policy)


if __name__ == "__main__":
    print("Passed:", ", ".join(scan()[1]))
