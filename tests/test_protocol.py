import json

import pytest

from app.game import new_game, step
from app.protocol import (
    FrameError,
    MatchOutcome,
    SeatStatus,
    parse_frame,
    snapshot,
    welcome,
)

MATCH_ID = "00000000-0000-4000-8000-000000000001"


@pytest.mark.parametrize(
    "frame",
    [
        {"v": 1, "type": "create"},
        {"v": 1, "type": "join", "code": "ABCD2345"},
        {"v": 1, "type": "resume", "code": "ABCD2345", "token": "A" * 43},
        {"v": 1, "type": "turn", "seq": 2_147_483_647, "dir": "N"},
        {"v": 1, "type": "turn", "seq": 1, "dir": "S", "match_id": MATCH_ID},
        {"v": 1, "type": "rematch", "match_id": MATCH_ID},
        {"v": 1, "type": "ready", "match_id": MATCH_ID, "rev": 2},
    ],
)
def test_valid_input_round_trip(frame):
    assert parse_frame(json.dumps(frame)).model_dump(exclude_unset=True) == frame


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "{",
        "null",
        "[]",
        '{"v":2,"type":"create"}',
        '{"v":true,"type":"create"}',
        '{"v":1.0,"type":"create"}',
        '{"v":"1","type":"create"}',
        '{"type":"create"}',
        '{"v":1,"type":"resume"}',
        '{"v":1,"type":"create","extra":null}',
        '{"v":1,"type":"join","code":"ABCD0234"}',
        '{"v":1,"type":"join","code":"abcd2345"}',
        '{"v":1,"type":"join","code":"ABCD2345\u005cn"}',
        '{"v":1,"type":"rematch"}',
        '{"v":1,"type":"rematch","match_id":"not-a-uuid"}',
        f'{{"v":1,"type":"ready","match_id":"{MATCH_ID}","rev":true}}',
        f'{{"v":1,"type":"ready","match_id":"{MATCH_ID}","rev":0}}',
    ],
)
def test_malformed_or_unsupported_input(raw):
    with pytest.raises(FrameError) as exc:
        parse_frame(raw)
    assert exc.value.close_code == 1008


@pytest.mark.parametrize(
    "extra",
    [
        {"seq": 0},
        {"seq": 2_147_483_648},
        {"seq": True},
        {"seq": 1.0},
        {"seq": "1"},
        {"dir": "north"},
        {"x": 3, "y": 6},
        {"score": 100},
        {"seat": "B"},
        {"match_id": "52"},
    ],
)
def test_untrusted_turn(extra):
    frame = {"v": 1, "type": "turn", "seq": 1, "dir": "E"} | extra
    with pytest.raises(FrameError):
        parse_frame(json.dumps(frame))


@pytest.mark.parametrize("token", ["A" * 42, "a" * 43 + "\n", "é" * 43, 7])
def test_untrusted_resume_token(token):
    frame = {"v": 1, "type": "resume", "code": "ABCD2345", "token": token}
    with pytest.raises(FrameError):
        parse_frame(json.dumps(frame))


def test_size_checked_in_utf8_bytes():
    message = '{"v":1,"type":"create"}'
    assert parse_frame(message.ljust(512)).type == "create"
    with pytest.raises(FrameError) as exc:
        parse_frame("é" * 257)
    assert exc.value.close_code == 1009


def test_waiting_snapshot_and_private_welcome():
    waiting = json.loads(
        snapshot(
            MATCH_ID,
            1,
            "WAITING",
            120_000,
            new_game(),
            {"A": SeatStatus(True, 0)},
            None,
        )
    )
    private = json.loads(welcome(MATCH_ID, "ABCD2345", "A", "fixture-secret", 0))
    assert private == {
        "v": 1,
        "type": "welcome",
        "match_id": MATCH_ID,
        "code": "ABCD2345",
        "seat": "A",
        "token": "fixture-secret",
        "ack": 0,
    }
    assert waiting["players"]["B"] is None
    assert waiting["occupied"] == [189]
    assert "fixture-secret" not in json.dumps(waiting)


def test_public_snapshots_match_examples_and_encode_unique_occupied_cells():
    seats = {"A": SeatStatus(True, 0), "B": SeatStatus(True, 0)}
    board = new_game()
    running = json.loads(snapshot(MATCH_ID, 3, "RUNNING", None, board, seats, None))
    assert running == {
        "v": 1,
        "type": "snapshot",
        "match_id": MATCH_ID,
        "rev": 3,
        "phase": "RUNNING",
        "tick": 0,
        "remaining_ms": None,
        "players": {
            "A": {
                "x": 3,
                "y": 6,
                "dir": "E",
                "connected": True,
                "crashed": False,
                "ack": 0,
            },
            "B": {
                "x": 27,
                "y": 14,
                "dir": "W",
                "connected": True,
                "crashed": False,
                "ack": 0,
            },
        },
        "occupied": [189, 461],
        "outcome": None,
    }
    board = step(board, {"A": "N"})
    seats["A"] = SeatStatus(False, 7)
    final = json.loads(
        snapshot(
            MATCH_ID, 5, "FINISHED", 30_000, board, seats, MatchOutcome("B", "forfeit")
        )
    )
    assert final["tick"] == 1
    assert final["occupied"] == sorted(set(final["occupied"])) == [158, 189, 460, 461]
    assert final["players"]["A"]["ack"] == 7
    assert not final["players"]["A"]["connected"]
    assert final["outcome"] == {"winner": "B", "reason": "forfeit"}
