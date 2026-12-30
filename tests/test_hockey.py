import asyncio
import json
from dataclasses import replace
from math import hypot

import pytest

from app.hockey import (
    MAX_PUCK_SPEED,
    SERVE_TICKS,
    TICK_SECONDS,
    Paddle,
    Puck,
    Rink,
    step,
)
from app.protocol import FrameError, PaddleTarget, parse_frame
from app.room import AdmissionRequest, Input, Outbox, RematchVote, Room

MATCH = "00000000-0000-4000-8000-000000000001"
TARGET = {"v": 1, "type": "paddle", "match_id": MATCH, "seq": 1, "x": 200, "y": 600}


@pytest.mark.parametrize(
    "fields",
    [
        {"seq": True},
        {"match_id": None},
        {"x": -1},
        {"y": 721},
        {"x": 2.5},
        {"score": 5},
    ],
)
def test_invalid_target(fields):
    with pytest.raises(FrameError):
        parse_frame(json.dumps(TARGET | fields))


def test_both_paddles_are_bounded_and_independent_of_message_order():
    start = Rink()
    targets = {"A": (0, 0), "B": (480, 720)}
    state = step(start, targets)
    assert state == step(start, dict(reversed(targets.items())))
    assert start == Rink()
    assert hypot(state.a.x - 240, state.a.y - 620) == pytest.approx(40)
    for _ in range(8):
        state = step(state, {})
    assert state.a == Paddle(62, 406, (62, 406))
    assert state.b == Paddle(418, 314, (418, 314))


def test_paddle_rebounds_and_fast_strike():
    state = Rink(puck=Puck(240, 568, 0, 900))
    assert step(state, {}).puck.vy == -900
    hit = step(state, {"A": (240, 390)}).puck
    assert hit.vy < 0 and hypot(hit.vx, hit.vy) <= MAX_PUCK_SPEED


def test_flat_hit_leaves_the_horizontal_lane():
    puck = step(Rink(puck=Puck(190, 620, 720, 0)), {}).puck
    assert puck.vx < 0 and puck.vy < 0


@pytest.mark.parametrize(
    "puck,axis", [(Puck(19, 300, -800, 100), "vx"), (Puck(100, 18, 0, -800), "vy")]
)
def test_walls_outside_the_goal_bounce(puck, axis):
    state = step(Rink(puck=puck), {})
    assert getattr(state.puck, axis) > 0
    assert state.a.score == state.b.score == 0


def test_goal_resets_puck_and_fifth_goal_freezes_result():
    state = step(Rink(puck=Puck(240, 700, 0, 400)), {})
    assert state.b.score == 1 and state.serve_ticks == SERVE_TICKS
    for _ in range(SERVE_TICKS):
        state = step(state, {})
        assert state.puck.y == 360
    assert step(state, {}).puck.y < 360
    state = replace(state, a=replace(state.a, score=4), puck=Puck(240, 20, 0, -400))
    final = step(state, {})
    assert final.a.score == 5 and final.outcome.winner == "A"
    assert step(final, {"B": (30, 30)}) == final


@pytest.mark.asyncio
async def test_hockey_ack_and_rematch_under_one_room_clock():
    a, b = Outbox(), Outbox()
    room = Room(MATCH, "ABCD2345", a, game="hockey", clock=lambda: 0)
    reply = asyncio.get_running_loop().create_future()
    room._dispatch(AdmissionRequest(b, reply), 0)
    move = Input(a, PaddleTarget(**TARGET))
    room._dispatch(move, 0)
    assert room.seats["A"].pending is None
    start = room.deadline
    room._advance(start)
    assert room.deadline == pytest.approx(start + TICK_SECONDS)
    room._dispatch(move, start)
    room._dispatch(Input(a, PaddleTarget(**(TARGET | {"seq": 2, "x": 110}))), start)
    room._dispatch(move, start)
    room._advance(room.deadline)
    frame = json.loads(await a.receive())
    assert frame == json.loads(await b.receive())
    assert frame["game"] == "hockey" and frame["players"]["A"]["ack"] == 2
    assert room.board.a.target == (110, 600)
    for _ in range(500):
        if room.phase == "FINISHED":
            break
        room._advance(room.deadline)
    assert room.phase == "FINISHED"
    end = room.deadline - 1
    for peer in (a, b):
        room._dispatch(RematchVote(peer, MATCH), end)
    assert room.board == Rink() and room.match_id != MATCH
    room._advance(room.deadline)
    room._dispatch(move, room.deadline - 0.01)
    assert room.seats["A"].pending is None
    assert room.seats["A"].ack == 0
