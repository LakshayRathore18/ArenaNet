import pytest
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient

from app.main import DEFAULT_ORIGIN, create_app

HOSTED = "https://rink-example.onrender.com"


def test_render_uses_assigned_origin_and_hides_metrics(monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setenv("RENDER_EXTERNAL_URL", HOSTED)
    monkeypatch.delenv("ARENA_ALLOWED_ORIGINS", raising=False)
    with TestClient(create_app(), client=("127.0.0.1", 12345)) as client:
        assert client.get("/healthz").json() == {"status": "ok"}
        assert client.get("/metrics").status_code == 404
        for origin in (DEFAULT_ORIGIN, "https://other.onrender.com"):
            with (
                pytest.raises(WebSocketDisconnect) as exc,
                client.websocket_connect("/ws", headers={"origin": origin}),
            ):
                pytest.fail("unexpected upgrade")
            assert exc.value.code == 1008
        with client.websocket_connect("/ws", headers={"origin": HOSTED}) as ws:
            ws.send_json({"v": 1, "type": "create", "game": "hockey"})
            assert ws.receive_json()["seat"] == "A"
            assert ws.receive_json()["phase"] == "WAITING"
            # Wait for a server close before TestClient cancels its socket task.
            ws.send_json({"v": 1, "type": "create", "game": "hockey"})
            assert ws.receive_json()["reason"] == "invalid"
            with pytest.raises(WebSocketDisconnect) as exc:
                ws.receive_json()
            assert exc.value.code == 1008


def test_render_missing_url_requires_explicit_origin(monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.delenv("RENDER_EXTERNAL_URL", raising=False)
    monkeypatch.delenv("ARENA_ALLOWED_ORIGINS", raising=False)
    assert not create_app().state.allowed_origins
    monkeypatch.setenv("ARENA_ALLOWED_ORIGINS", "https://rink.example")
    assert create_app().state.allowed_origins == {"https://rink.example"}
