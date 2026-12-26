"""Local tests use fixtures only. No Docker daemon or cloud credentials required."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

from live import metrics, monitor, server

HEADERS = {server.CONTROL: "local"}
WEB = Path(__file__).resolve().parents[1] / "live" / "web"


def test_cgroup_counters(tmp_path):
    for filename, text in {
        "cpu.stat": "usage_usec 3250000\nsystem_usec 250000",
        "cpu.max": "50000 100000",
        "memory.current": "102400",
        "memory.max": "134217728",
        "io.stat": "8:0 rbytes=123 wbytes=100 rios=12\n8:1 rbytes=0 wbytes=33",
    }.items():
        (tmp_path / filename).write_text(text)
    values = metrics.collect(123, tmp_path)
    assert values["cpu_limit_cores"] == 0.5
    assert values["cpu_seconds_total"] == 3.25
    assert values["memory_bytes"] == 102400
    assert values["memory_limit_bytes"] == 128 * 1024**2
    assert values["io_bytes_total"] == 256
    body = metrics.exposition(values)
    assert "# TYPE cloudscope_cpu_seconds_total counter" in body
    assert "cloudscope_started_seconds 123\n" in body
    (tmp_path / "cpu.max").write_text("max 100000")
    with pytest.raises(ValueError):
        metrics.collect(123, tmp_path)


@pytest.mark.parametrize("up,last,expected", [(0, 998, 0), (1, 975, None), (1, 999, 1)])
def test_missing_or_failed_samples_never_show_healthy_usage(
    monkeypatch, up, last, expected
):
    def fake(path, **params):
        def sample(value, key=None):
            return {
                "metric": {"service": "worker", "__name__": key},
                "value": [1000, str(value)],
            }

        if path == "query_range":
            return {
                "result": [
                    {
                        "metric": {"service": "worker"},
                        "values": [[990, "6.2"], [992, "NaN"]],
                    }
                ]
            }
        if path == "alerts":
            return {"alerts": []}
        if params["query"].startswith("timestamp"):
            return {"result": [sample(last)]}
        if params["query"].startswith("{"):
            return {"result": [sample(up, "up"), sample(27, "cloudscope_cpu_percent")]}
        return {"result": []}

    monkeypatch.setattr(monitor, "prometheus", fake)
    result = monitor.snapshot(300, "cpu", 1000)
    console, worker = result["services"]
    assert console["up"] is None
    assert worker["up"] == expected
    assert worker.get("cpu") == (27 if expected else None)
    assert result["history"]["worker"] == [[990, 6.2], [992, None]]


def test_console_limits_and_error_handling(monkeypatch):
    outbound = Mock(side_effect=OSError("sensitive upstream message"))
    monkeypatch.setattr(monitor.LOCAL, "open", outbound)
    with TestClient(server.create_app("console", WEB)) as client:
        assert client.get("/").status_code == 200
        assert client.get("/api/live?window=9000000").status_code == 400
        assert client.get("/api/live?chart=unknown").status_code == 422
        assert client.post("/api/drill/restart").status_code == 403
        assert (
            client.post(
                "/api/drill/restart",
                headers={**HEADERS, "Sec-Fetch-Site": "cross-site"},
            ).status_code
            == 403
        )
        assert client.post("/api/drill/other", headers=HEADERS).status_code == 422
        outbound.assert_not_called()
        response = client.post("/api/drill/restart", headers=HEADERS)
        assert response.status_code == 503
        assert (
            outbound.call_args.args[0].full_url == "http://worker:8080/exercise/restart"
        )
        response = client.get("/api/live")
        assert response.status_code == 503 and "sensitive" not in response.text


@pytest.mark.parametrize("action", ["restart", "load"])
def test_one_drill_at_a_time(monkeypatch, tmp_path, action):
    marker = tmp_path / "marker"
    monkeypatch.setattr(server, "MARKER", marker)
    monkeypatch.setattr(server, "STARTED", 0)
    monkeypatch.setattr(server, "workload", AsyncMock())
    exit_worker = AsyncMock()
    monkeypatch.setattr(server, "exit_worker", exit_worker)
    with TestClient(server.create_app("worker")) as client:
        assert client.get("/api/live").status_code == 404
        assert client.post("/exercise/restart").status_code == 403
        assert client.post("/exercise/" + action, headers=HEADERS).status_code == 200
        assert client.post("/exercise/load", headers=HEADERS).status_code == 409
        assert marker.exists() == (action == "restart")
        assert exit_worker.await_count == int(action == "restart")


def test_worker_stops_reporting_health_when_batch_loop_stops(monkeypatch, tmp_path):
    monkeypatch.setattr(server, "MARKER", tmp_path / "marker")
    monkeypatch.setattr(server, "workload", AsyncMock())
    monkeypatch.setattr(
        metrics, "collect", lambda started: {"started_seconds": started}
    )
    with TestClient(server.create_app("worker")) as client:
        assert client.get("/healthz").status_code == 503
        assert client.get("/metrics").status_code == 503


def test_worker_requires_recent_batch_progress(monkeypatch, tmp_path):
    async def stalled(app):
        await asyncio.Event().wait()

    monkeypatch.setattr(server, "MARKER", tmp_path / "marker")
    monkeypatch.setattr(server, "workload", stalled)
    monkeypatch.setattr(
        metrics, "collect", lambda started: {"started_seconds": started}
    )
    app = server.create_app("worker")
    with TestClient(app) as client:
        app.state.last_batch = 0
        assert client.get("/healthz").status_code == 503
        assert client.get("/metrics").status_code == 503
        app.state.last_batch = server.time.monotonic()
        assert client.get("/healthz").status_code == 200
        assert client.get("/metrics").status_code == 200
