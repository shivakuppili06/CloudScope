"""Test, build, deploy and verify a disposable, local Kind cluster."""

import json
import os
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from ops.policy import ROOT, scan

APP = "cloudscope-worker"


def run(*args, timeout=300, capture=False, data=None):
    result = subprocess.run(
        args,
        cwd=ROOT,
        check=True,
        timeout=timeout,
        input=data,
        text=True,
        stdout=subprocess.PIPE if capture else None,
    )
    return result.stdout.strip() if capture else None


def ready_ids(items):
    return {
        p["metadata"]["uid"]: p["metadata"]["name"]
        for p in items
        if not p["metadata"].get("deletionTimestamp")
        and any(
            c["type"] == "Ready" and c["status"] == "True"
            for c in p["status"].get("conditions", [])
        )
    }


def exercise(kube):
    def wait(count, removed=None):
        deadline = time.monotonic() + 150
        while time.monotonic() < deadline:
            items = json.loads(
                kube("get", "pods", "-l", f"app={APP}", "-o", "json", capture=True)
            )["items"]
            ready = ready_ids(items)
            if len(ready) == count and len(items) == count and removed not in ready:
                print(f"Ready workers: {count}", flush=True)
                return ready
            time.sleep(2)
        kube("get", "pods", "-o", "wide")
        kube("get", "events", "--sort-by=.lastTimestamp")
        raise TimeoutError("Worker readiness check failed")

    wait(1)
    kube("scale", "deployment/" + APP, "--replicas=3")
    before = wait(3)
    victim = next(iter(before))
    start = time.monotonic()
    kube("delete", "pod", before[victim], "--wait=false")
    after = wait(3, victim)
    elapsed = round(time.monotonic() - start, 1)
    if len(before.keys() & after.keys()) != 2:
        raise RuntimeError("Expected exactly one replacement")
    print(f"New pod UID verified after {elapsed}s", flush=True)
    kube("scale", "deployment/" + APP, "--replicas=1")
    wait(1)
    return {
        "ready_replicas": [1, 3, 3, 1],
        "replaced_pods": 1,
        "observed_seconds": elapsed,
    }


def main():
    os.environ.update(
        DOCKER_CONTEXT="desktop-linux",
        KIND_EXPERIMENTAL_PROVIDER="docker",
        CHECKPOINT_DISABLE="1",
        CLOUDSCOPE_MODE="demo",
        AWS_EC2_METADATA_DISABLED="true",
    )
    for key in ("DOCKER_HOST", "KUBERNETES_MASTER"):
        os.environ.pop(key, None)
    manifest, passed = scan()
    print("Policy checks:", ", ".join(passed), flush=True)
    run(
        sys.executable,
        "-m",
        "ruff",
        "check",
        "app.py",
        "cloudscope",
        "live",
        "ops",
        "tests",
    )
    with tempfile.TemporaryDirectory(prefix="cloudscope-tests-") as tmp:
        run(
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "--ignore=tests/test_trial.py",
            "--basetemp",
            str(Path(tmp) / "pytest"),
            "-p",
            "no:cacheprovider",
        )
    run(
        "terraform",
        "-chdir=infra",
        "init",
        "-backend=false",
        "-input=false",
        "-lockfile=readonly",
    )
    run("terraform", "-chdir=infra", "validate")
    run("terraform", "-chdir=infra", "test")
    host = run(
        "docker",
        "context",
        "inspect",
        "desktop-linux",
        "--format",
        "{{.Endpoints.docker.Host}}",
        capture=True,
    )
    if host != "npipe:////./pipe/dockerDesktopLinuxEngine":
        raise RuntimeError("Use local Docker Desktop for Windows in Linux mode.")
    name = "cloudscope-" + uuid.uuid4().hex[:10]
    image = "cloudscope-worker:local"
    run("docker", "build", "--build-context", "assets=./static", "-t", image, "./live")
    with tempfile.TemporaryDirectory(prefix="cloudscope-") as temp:
        cfg = str(Path(temp) / "config")
        os.environ["KUBECONFIG"] = cfg

        def kube(*args, **kw):
            return run(
                "kubectl",
                "--kubeconfig",
                cfg,
                "--context",
                "kind-" + name,
                "--request-timeout=20s",
                *args,
                **kw,
            )

        print("Disposable cluster:", name, flush=True)
        try:
            run(
                "kind",
                "create",
                "cluster",
                "--name",
                name,
                "--kubeconfig",
                cfg,
                "--wait",
                "120s",
                timeout=600,
            )
            run("kind", "load", "docker-image", image, "--name", name)
            kube("apply", "-f", "-", data=json.dumps(manifest))
            proof = exercise(kube)
        finally:
            run("kind", "delete", "cluster", "--name", name, "--kubeconfig", cfg)
            if name in run("kind", "get", "clusters", capture=True).splitlines():
                raise RuntimeError("Cluster cleanup incomplete: " + name)
    proof.update(
        completed_utc=datetime.now(UTC).isoformat(),
        cluster_removed=True,
        policy_checks=passed,
    )
    out = ROOT / "data" / "pipeline.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(proof, indent=2), encoding="utf-8")
    print("PASS. Evidence:", out)


if __name__ == "__main__":
    main()
