import pytest
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient

from app import gateway
from app.main import create_app

ORIGIN = {"origin": "http://127.0.0.1:8000"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("ARENA_ALLOWED_ORIGINS", raising=False)
    with TestClient(create_app()) as client:
        yield client


def test_exact_origin_required_and_override_supported(monkeypatch, client):
    for headers in ({}, {"origin": "http://127.0.0.1:8001"}, {"origin": "null"}):
        with (
            pytest.raises(WebSocketDisconnect) as exc,
            client.websocket_connect("/ws", headers=headers),
        ):
            pytest.fail("unexpected upgrade")
        assert exc.value.code == 1008

    alternate = "http://localhost:8899"
    monkeypatch.setenv("ARENA_ALLOWED_ORIGINS", f" {alternate} , http://127.0.0.1:8899")
    with (
        TestClient(create_app()) as configured,
        configured.websocket_connect("/ws", headers={"origin": alternate}) as ws,
    ):
        ws.send_json({"v": 1, "type": "create"})
        assert ws.receive_json()["seat"] == "A"
        assert ws.receive_json()["phase"] == "WAITING"
        ws.send_json({"v": 1, "type": "create"})
        assert ws.receive_json()["reason"] == "invalid"
        with pytest.raises(WebSocketDisconnect):
            ws.receive_text()


@pytest.mark.parametrize(
    ("payload", "reason", "close_code"),
    [
        ('{"v":1,"type":"join","code":"ABCD2345"}', "unavailable", 1008),
        ('{"v":1,"type":"turn","seq":1,"dir":"N"}', "invalid", 1008),
        (b'{"v":1,"type":"create"}', "invalid", 1008),
        ("é" * 257, "invalid", 1009),
    ],
)
def test_rejected_admissions_return_error_then_close(
    client, payload, reason, close_code
):
    with client.websocket_connect("/ws", headers=ORIGIN) as ws:
        if isinstance(payload, bytes):
            ws.send_bytes(payload)
        else:
            ws.send_text(payload)
        assert ws.receive_json() == {"v": 1, "type": "error", "reason": reason}
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_text()
        assert exc.value.code == close_code


def test_idle_handshake_uses_capacity_and_expires(client, monkeypatch):
    monkeypatch.setattr(gateway, "HANDSHAKE_SECONDS", 0.5)
    monkeypatch.setattr(gateway, "CONNECTION_CAPACITY", 1)
    with client.websocket_connect("/ws", headers=ORIGIN) as idle:
        with (
            pytest.raises(WebSocketDisconnect) as exc,
            client.websocket_connect("/ws", headers=ORIGIN),
        ):
            pytest.fail("opened a socket above the cap")
        assert exc.value.code == 1013
        assert idle.receive_json()["reason"] == "invalid"
        with pytest.raises(WebSocketDisconnect):
            idle.receive_text()

    with client.websocket_connect("/ws", headers=ORIGIN) as ws:
        ws.send_json({"v": 1, "type": "create"})
        assert ws.receive_json()["type"] == "welcome"
        assert ws.receive_json()["phase"] == "WAITING"
        # Wait for the gateway to close before the test client cancels its task.
        ws.send_json({"v": 1, "type": "create"})
        assert ws.receive_json()["reason"] == "invalid"
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_text()
        assert exc.value.code == 1008


def test_private_welcome_precedes_state_and_excess_turns_pause(client, monkeypatch):
    monkeypatch.setattr(gateway, "monotonic", lambda: 0.0)
    with client.websocket_connect("/ws", headers=ORIGIN) as a:
        a.send_json({"v": 1, "type": "create"})
        a_welcome = a.receive_json()
        assert a_welcome["type"] == "welcome"
        assert a.receive_json()["phase"] == "WAITING"

        with client.websocket_connect("/ws", headers=ORIGIN) as b:
            b.send_json({"v": 1, "type": "join", "code": a_welcome["code"]})
            b_welcome = b.receive_json()
            assert b_welcome["type"] == "welcome"
            assert a_welcome["token"] != b_welcome["token"]
            assert a.receive_json() == b.receive_json()

            for seq in range(1, 32):
                a.send_json({"v": 1, "type": "turn", "seq": seq, "dir": "N"})
            assert a.receive_json()["reason"] == "rate_limited"
            with pytest.raises(WebSocketDisconnect) as exc:
                a.receive_text()
            assert exc.value.code == 1013
            paused = b.receive_json()
            assert paused["phase"] == "PAUSED"
            assert paused["outcome"] is None

    assert client.app.state.gateway.open_sockets == 0
