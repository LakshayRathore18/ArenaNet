import json
import logging

from fastapi.testclient import TestClient

from app.main import DEFAULT_ORIGIN, create_app
from app.metrics import Histogram


def test_histogram_uses_inclusive_cumulative_buckets():
    histogram = Histogram()
    for seconds in (0, 0.001, 0.001001, 0.501):
        histogram.observe(seconds)
    values = histogram.cumulative()
    assert values["1"] == 2 and values["2"] == 3
    assert values["500"] == 3 and values["overflow"] == 4


def test_metrics_loopback_only():
    with TestClient(create_app(), client=("192.0.2.10", 12345)) as client:
        assert (
            client.get("/metrics", headers={"X-Forwarded-For": "127.0.0.1"}).status_code
            == 404
        )


def test_admissions_metrics_and_lifecycle_are_redacted(caplog, monkeypatch):
    monkeypatch.delenv("ARENA_ALLOWED_ORIGINS", raising=False)
    caplog.set_level(logging.INFO, logger="uvicorn.error.arenanet")
    with (
        TestClient(create_app(), client=("127.0.0.1", 12345)) as client,
        client.websocket_connect("/ws", headers={"origin": DEFAULT_ORIGIN}) as host,
    ):
        host.send_json({"v": 1, "type": "create"})
        welcome = host.receive_json()
        assert host.receive_json()["phase"] == "WAITING"
        with client.websocket_connect("/ws", headers={"origin": DEFAULT_ORIGIN}) as bad:
            bad.send_json({"v": 1, "type": "join", "code": "untrusted-string"})
            assert bad.receive_json()["reason"] == "invalid"
        response = client.get("/metrics")
        data = response.json()
        assert response.headers["Cache-Control"] == "no-store"
        assert data["admissions"]["accepted"] == data["admissions"]["invalid"] == 1
        assert data["rooms_by_phase"]["WAITING"] == 1
        assert data["snapshots_sent"] == 1 and data["payload_bytes_sent"] > 0
    events = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name == "uvicorn.error.arenanet"
    ]
    assert {event["event"] for event in events} >= {"created", "retired"}
    assert {event["match_id"] for event in events} == {welcome["match_id"]}
    for value in (welcome["token"], welcome["code"], "untrusted-string"):
        assert value not in response.text and value not in caplog.text
