from datetime import UTC, datetime
from unittest.mock import Mock

import pytest
from botocore.exceptions import NoCredentialsError
from fastapi.testclient import TestClient

from app import create_app
from cloudscope import aws
from cloudscope.store import History

HEADERS = {"X-CloudScope": "scan"}


def test_demo_offline_and_persistent(tmp_path, monkeypatch):
    monkeypatch.setenv("CLOUDSCOPE_MODE", "demo")
    mock = Mock(side_effect=AssertionError("Unexpected AWS call"))
    monkeypatch.setattr(aws, "scan", mock)
    with TestClient(create_app(tmp_path)) as api:
        assert api.get("/").status_code == 200
        assert api.get("/healthz").json()["mode"] == "demo"
        assert api.get("/api/scans").json()["selected"] == 30
        assert api.post("/api/scans").status_code == 403
        assert (
            api.get("/api/scans", headers={"host": "untrusted.invalid"}).status_code
            == 400
        )
        assert api.post("/api/scans", headers=HEADERS).json()["selected"] == 31
        assert len(api.get("/api/scans?snapshot=1").json()["rows"]) == 98
        assert api.get("/api/scans?snapshot=999").status_code == 404
    with TestClient(create_app(tmp_path)) as api:
        assert api.get("/api/scans").json()["selected"] == 31
    mock.assert_not_called()


def test_live_failures_keep_prior_scan(tmp_path, monkeypatch):
    monkeypatch.setenv("CLOUDSCOPE_MODE", "aws")
    monkeypatch.setenv("CLOUDSCOPE_ACCOUNT_ID", "123456789012")
    monkeypatch.setenv("CLOUDSCOPE_REGIONS", "us-east-1,us-east-1")
    mock = Mock(side_effect=[[], NoCredentialsError(), aws.AccountMismatch()])
    monkeypatch.setattr(aws, "scan", mock)
    with TestClient(create_app(tmp_path)) as api:
        assert api.get("/api/scans").json()["history"] == []
        assert api.post("/api/scans", headers=HEADERS).json()["regions"] == [
            "us-east-1"
        ]
        assert api.post("/api/scans", headers=HEADERS).status_code == 502
        assert api.post("/api/scans", headers=HEADERS).status_code == 403
        assert len(api.get("/api/scans").json()["history"]) == 1


def test_configuration_is_explicit(monkeypatch):
    monkeypatch.setenv("CLOUDSCOPE_MODE", "aws")
    monkeypatch.delenv("CLOUDSCOPE_ACCOUNT_ID", raising=False)
    with pytest.raises(ValueError):
        create_app()


def test_demo_scenarios_never_call_aws(monkeypatch, tmp_path):
    monkeypatch.setenv("CLOUDSCOPE_MODE", "demo")
    monkeypatch.setattr(
        aws.boto3, "Session", Mock(side_effect=AssertionError("Unexpected AWS session"))
    )
    with TestClient(create_app(tmp_path)) as api:
        for case, count, issues in [
            ("baseline", 128, 18),
            ("recovered", 128, 13),
            ("optimized", 115, 0),
        ]:
            res = api.post(f"/api/scans?scenario={case}", headers=HEADERS)
            rows = res.json()["rows"]
            assert len(rows) == count
            assert sum(bool(r["rule"]) for r in rows) == issues
        assert api.post("/api/scans?scenario=aws", headers=HEADERS).status_code == 400


def test_retention(tmp_path):
    history = History(tmp_path / "test.sqlite3", ["us-east-1"])
    now = datetime.now(UTC)
    history.initialize(now, False)
    for _ in range(121):
        history.save(now, [])
    assert len(history.read()["history"]) == 120
    with pytest.raises(KeyError):
        history.read(1)
