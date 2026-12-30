import asyncio
import json
from dataclasses import dataclass

import pytest

from app.protocol import Turn
from app.room import (
    COMMAND_CAPACITY,
    COUNTDOWN_SECONDS,
    RETENTION_SECONDS,
    TICK_SECONDS,
    WAIT_SECONDS,
    Accepted,
    Disconnect,
    Input,
    JoinRequest,
    Outbox,
    Room,
)


@dataclass
class Clock:
    now: float = 0.0

    def __call__(self):
        return self.now


@pytest.fixture
def match():
    clock = Clock()
    a, b = Outbox(), Outbox()
    return Room("match", "ABCD2345", a, clock=clock), clock, a, b


def turn(peer, seq, direction):
    return Input(peer, Turn(v=1, type="turn", seq=seq, dir=direction))


def start_countdown(room, clock, b):
    reply = asyncio.get_running_loop().create_future()
    assert room._dispatch(JoinRequest(b, reply), clock())
    assert isinstance(reply.result(), Accepted)
    return room.deadline


async def read(peer):
    return json.loads(await asyncio.wait_for(peer.receive(), 1))


@pytest.mark.asyncio
async def test_boundaries_advance_before_queued_turn_and_ack_only_consumption(match):
    room, clock, a, b = match
    waiting = await read(a)
    assert waiting["phase"] == "WAITING"
    assert waiting["remaining_ms"] == WAIT_SECONDS * 1000
    clock.now = start_countdown(room, clock, b)
    assert clock.now == COUNTDOWN_SECONDS
    countdown = await read(a)
    assert countdown == await read(b)
    assert countdown["remaining_ms"] == COUNTDOWN_SECONDS * 1000

    assert room._dispatch(turn(a, 99, "S"), clock() - 0.001)
    assert room._advance(clock())
    start = await read(a)
    assert start == await read(b)
    assert start["phase"] == "RUNNING"
    assert start["tick"] == 0
    assert start["players"]["A"]["ack"] == 0

    first = room.deadline
    assert first == clock() + TICK_SECONDS
    room._dispatch(turn(a, 1, "N"), first - 0.01)
    room._dispatch(turn(a, 2, "W"), first - 0.01)  # Reverse of the starting heading.
    room._dispatch(turn(a, 5, "S"), first - 0.01)
    room._dispatch(turn(a, 5, "N"), first - 0.01)
    room._dispatch(turn(a, 4, "N"), first - 0.01)
    room._dispatch(turn(b, 3, "W"), first - 0.01)  # Straight is also acknowledged.
    assert room.seats["A"].ack == room.seats["B"].ack == 0

    room._dispatch(turn(a, 8, "E"), first)  # Exact boundary applies this next tick.
    state = await read(a)
    assert state == await read(b)
    assert state["tick"] == 1
    assert state["players"]["A"] == {
        "x": 3,
        "y": 7,
        "dir": "S",
        "connected": True,
        "crashed": False,
        "ack": 5,
    }
    assert state["players"]["B"]["ack"] == 3
    room._dispatch(turn(b, 3, "N"), first + 0.01)
    assert room._advance(room.deadline)
    state = await read(a)
    assert state["tick"] == 2
    assert state["players"]["A"]["ack"] == 8
    assert state["players"]["A"]["dir"] == "E"
    assert state["players"]["B"]["ack"] == 3
    assert state["players"]["B"]["dir"] == "W"


@pytest.mark.asyncio
async def test_rejected_reverse_preserves_previous_pending_turn(match):
    room, clock, a, b = match
    clock.now = start_countdown(room, clock, b)
    room._advance(clock())
    room._dispatch(turn(a, 1, "N"), clock())
    room._dispatch(turn(a, 2, "W"), clock())
    room._advance(room.deadline)
    assert room.board.a.direction == "N"
    assert room.seats["A"].ack == 1


@pytest.mark.asyncio
async def test_stalled_clock_steps_once_even_with_full_command_queue(match):
    room, clock, a, b = match
    clock.now = start_countdown(room, clock, b)
    room._advance(clock())
    due = room.deadline
    for seq in range(1, COMMAND_CAPACITY + 1):
        assert room.turn(a, turn(a, seq, "E").turn)
    assert not room.turn(a, turn(a, COMMAND_CAPACITY + 1, "E").turn)
    clock.now = due + 1.0
    while not room.commands.empty():
        assert room._dispatch(room.commands.get_nowait(), clock())
    assert room.board.tick == room.overruns == 1
    assert room.last_tick_lateness_seconds == pytest.approx(1.0)
    assert room.deadline == clock() + TICK_SECONDS
    assert room.seats["A"].ack == 0
    assert room._advance(room.deadline)
    assert room.seats["A"].ack == COMMAND_CAPACITY


@pytest.mark.asyncio
async def test_forfeit_frozen_until_expiry_and_latest_snapshot_wins(match):
    room, clock, a, b = match
    start_countdown(room, clock, b)
    assert room._dispatch(Disconnect(a), clock())
    final = await read(b)  # Countdown replaced by terminal without blocking the room.
    assert final["phase"] == "FINISHED"
    assert final["tick"] == 0
    assert final["outcome"] == {"winner": "B", "reason": "forfeit"}
    deadline = room.deadline
    assert deadline == clock() + RETENTION_SECONDS
    room._dispatch(turn(b, 1, "S"), clock())
    room._dispatch(Disconnect(b), clock())
    assert room.deadline == deadline
    assert room.board.tick == 0
    assert room.outcome.winner == "B"
    assert not room._advance(deadline)


@pytest.mark.asyncio
async def test_waiting_disconnect_and_expiry_win_at_the_boundary(match):
    room, clock, a, b = match
    assert not room._dispatch(Disconnect(a), clock())
    reply = asyncio.get_running_loop().create_future()
    assert not room._dispatch(JoinRequest(b, reply), room.deadline)
    assert reply.result() == "unavailable"


@pytest.mark.asyncio
async def test_queued_disconnect_gets_space_and_terminates_owner(match):
    room, _, a, b = match
    for seq in range(1, COMMAND_CAPACITY + 1):
        assert room.turn(b, turn(b, seq, "W").turn)
    disconnect = asyncio.create_task(room.disconnect(a))
    owner = asyncio.create_task(room.run())
    try:
        await asyncio.wait_for(asyncio.gather(disconnect, owner), 1)
        assert room.closed.is_set()
        assert room.commands.empty()
        assert await a.receive() is None
    finally:
        owner.cancel()
        disconnect.cancel()
        await asyncio.gather(owner, disconnect, return_exceptions=True)
