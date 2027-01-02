import asyncio
import json
from dataclasses import dataclass
from uuid import UUID

import pytest

from app.protocol import PaddleTarget, Ready, Turn
from app.room import (
    COMMAND_CAPACITY,
    COUNTDOWN_SECONDS,
    GRACE_SECONDS,
    RETENTION_SECONDS,
    TICK_SECONDS,
    WAIT_SECONDS,
    Accepted,
    AdmissionRequest,
    Disconnect,
    Input,
    Outbox,
    ReadyReply,
    RematchVote,
    Room,
)

MATCH_ID = "00000000-0000-4000-8000-000000000001"


@dataclass
class Clock:
    now: float = 0.0

    def __call__(self):
        return self.now


@pytest.fixture
def match():
    clock = Clock()
    a, b = Outbox(), Outbox()
    return Room(MATCH_ID, "ABCD2345", a, clock=clock), clock, a, b


def turn(peer, seq, direction, *, match_id=None):
    return Input(
        peer, Turn(v=1, type="turn", seq=seq, dir=direction, match_id=match_id)
    )


def start_countdown(room, clock, b):
    reply = asyncio.get_running_loop().create_future()
    assert room._dispatch(AdmissionRequest(b, reply), clock())
    assert isinstance(reply.result(), Accepted)
    return room.deadline


async def read(peer):
    return json.loads(await asyncio.wait_for(peer.receive(), 1))


def resume(room, peer, token, now):
    reply = asyncio.get_running_loop().create_future()
    room._dispatch(AdmissionRequest(peer, reply, token), now)
    accepted = reply.result()
    return json.loads(accepted.welcome) if isinstance(accepted, Accepted) else accepted


def finish_round(room, clock, a, b):
    clock.now = start_countdown(room, clock, b)
    assert room._dispatch(RematchVote(a, room.match_id), clock())
    assert room.phase == "RUNNING" and not room.rematch_ready
    room._dispatch(turn(a, 4, "N"), clock())
    for _ in range(28):
        clock.now = room.deadline
        room._advance(clock())
        if room.phase == "FINISHED":
            break
    assert room.phase == "FINISHED" and room.seats["A"].ack == 4


@pytest.mark.asyncio
async def test_rematch_keeps_seats_and_starts_new_round_after_two_votes(match):
    room, clock, a, b = match
    finish_round(room, clock, a, b)
    final = await read(a)
    tokens = {seat: player.token for seat, player in room.seats.items()}
    retention_end = room.deadline

    room._dispatch(RematchVote(a, MATCH_ID), clock())
    requested = await read(a)
    assert requested == await read(b)
    assert requested["rematch_ready"] == ["A"]
    assert requested["outcome"] == final["outcome"]
    room._dispatch(RematchVote(a, MATCH_ID), clock())
    assert room.rev == requested["rev"] and room.deadline == retention_end

    room._dispatch(RematchVote(b, MATCH_ID), clock())
    restart = await read(a)
    assert restart == await read(b)
    assert restart["phase"] == "COUNTDOWN" and restart["tick"] == 0
    assert UUID(restart["match_id"]).version == 4 and restart["match_id"] != MATCH_ID
    assert restart["previous_match_id"] == MATCH_ID
    assert restart["rev"] > requested["rev"]
    assert restart["outcome"] is None and "rematch_ready" not in restart
    assert restart["occupied"] == [189, 461]
    assert all(player["ack"] == 0 for player in restart["players"].values())
    assert tokens == {seat: player.token for seat, player in room.seats.items()}

    clock.now = room.deadline
    room._dispatch(turn(b, 40, "N", match_id=MATCH_ID), clock())
    room._dispatch(turn(b, 39, "N"), clock())
    room._dispatch(turn(b, 1, "S", match_id=room.match_id), clock())
    room._advance(room.deadline)
    next_tick = await read(b)
    assert next_tick["players"]["B"]["ack"] == 1
    assert next_tick["players"]["B"]["dir"] == "S"


@pytest.mark.asyncio
async def test_rematch_vote_is_bound_to_active_connection_and_retention(match):
    room, clock, a, b = match
    finish_round(room, clock, a, b)
    room._dispatch(RematchVote(a, MATCH_ID), clock())
    token = room.seats["A"].token
    room._dispatch(Disconnect(a), clock())
    room._dispatch(RematchVote(b, MATCH_ID), clock())
    assert "rematch_ready" not in await read(b)

    replacement = Outbox()
    assert resume(room, replacement, token, clock())["match_id"] == MATCH_ID
    room._dispatch(RematchVote(a, MATCH_ID), clock())
    room._dispatch(RematchVote(b, "wrong-match"), clock())
    assert not room.rematch_ready
    room._dispatch(RematchVote(b, MATCH_ID), clock())
    assert room.rematch_ready == {"B"}
    assert not room._dispatch(RematchVote(replacement, MATCH_ID), room.deadline)
    assert room.phase == "FINISHED" and room.match_id == MATCH_ID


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
async def test_grace_ends_in_forfeit_and_retention_does_not_move(match):
    room, clock, a, b = match
    start_countdown(room, clock, b)
    assert room._dispatch(Disconnect(a), clock())
    assert room.deadline == GRACE_SECONDS
    paused = await read(b)  # Countdown replaced by pause without blocking the room.
    assert paused["phase"] == "PAUSED"
    assert paused["remaining_ms"] == GRACE_SECONDS * 1000
    assert paused["outcome"] is None
    assert not paused["players"]["A"]["connected"]
    # At the deadline, B is still present when expiry is evaluated.
    clock.now = room.deadline
    assert room._dispatch(Disconnect(b), clock())
    final = await read(b)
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
@pytest.mark.parametrize("first_seat", ["A", "B"])
async def test_two_absences_do_not_extend_grace_or_move_the_board(match, first_seat):
    room, clock, a, b = match
    first, second = (a, b) if first_seat == "A" else (b, a)
    second_seat = "B" if first_seat == "A" else "A"
    clock.now = start_countdown(room, clock, b)
    assert room._advance(clock())
    room._dispatch(turn(a, 1, "N"), clock())
    room._dispatch(turn(b, 1, "S"), clock())
    assert room._dispatch(Disconnect(first), clock())
    assert all(player.pending is None for player in room.seats.values())
    deadline = room.deadline
    clock.now += 2
    assert room._dispatch(turn(second, 2, "N"), clock())
    assert room._dispatch(Disconnect(second), clock())
    assert room.seats[second_seat].absent_until == clock() + GRACE_SECONDS
    assert room.deadline == deadline
    assert room._advance(deadline - 0.001)
    assert room.phase == "PAUSED" and room.board.tick == 0
    assert room._advance(deadline)
    assert room.phase == "FINISHED" and room.board.tick == 0
    assert room.outcome.winner is None and room.outcome.reason == "abandoned"


@pytest.mark.asyncio
async def test_short_absences_preserve_countdown_and_exhaust_pause_budget(match):
    room, clock, a, b = match
    start_countdown(room, clock, b)
    clock.now = 1.0
    player = room.seats["A"]
    for _ in range(3):
        assert room._dispatch(Disconnect(a), clock())
        clock.now += 9
        assert room._advance(clock()) and room.phase == "PAUSED"
        a = Outbox()
        assert resume(room, a, player.token, clock())["seat"] == "A"
        assert room.phase == "COUNTDOWN" and room.deadline == clock() + 2
    assert room._dispatch(Disconnect(a), clock())
    assert room.deadline == clock() + 3
    assert room._advance(room.deadline)
    assert room.outcome.winner == "B" and room.outcome.reason == "forfeit"
    assert room.board.tick == 0


@pytest.mark.asyncio
async def test_replacement_discards_pending_and_fences_old_input_and_close(match):
    room, clock, a, b = match
    token = json.loads(room.created.welcome)["token"]
    clock.now = start_countdown(room, clock, b)
    room._advance(clock())
    room._dispatch(turn(a, 7, "E"), clock())
    clock.now = room.deadline
    room._advance(clock())
    room._dispatch(turn(a, 100, "N"), clock())
    wrong_token = ("B" if token[0] == "A" else "A") + token[1:]
    assert resume(room, Outbox(), wrong_token, clock()) == "unavailable"
    assert room.seats["A"].connection is a
    first, latest = Outbox(), Outbox()
    assert resume(room, first, token, clock()) == resume(room, latest, token, clock())
    assert (await read(latest))["players"]["A"]["ack"] == 7
    assert a.replaced and first.replaced
    assert await a.receive() is None and await first.receive() is None
    for stale in (a, first):
        room._dispatch(turn(stale, 101, "N"), clock())
        room._dispatch(Disconnect(stale), clock())
    assert room.phase == "RUNNING"
    assert room.seats["A"].pending is None
    room._dispatch(turn(latest, 8, "S"), clock())
    assert room._advance(room.deadline)
    assert room.board.a.direction == "S"
    assert room.seats["A"].ack == 8


@pytest.mark.asyncio
@pytest.mark.parametrize("offset", [-0.001, 0.0, 1.0])
async def test_running_resume_respects_grace_and_terminal_retention(match, offset):
    room, clock, a, b = match
    token = room.seats["A"].token
    clock.now = start_countdown(room, clock, b)
    room._advance(clock())
    clock.now = room.deadline
    room._advance(clock())
    frozen = room.board
    room._dispatch(Disconnect(a), clock())
    clock.now = room.deadline + offset
    fresh = Outbox()
    assert resume(room, fresh, token, clock())["seat"] == "A"
    assert room.board is frozen
    if offset < 0:
        assert room.phase == "RUNNING" and room.outcome is None
        assert room.deadline == clock() + TICK_SECONDS
    else:
        assert room.phase == "FINISHED" and room.outcome.winner == "B"
        retained = room.deadline
        assert resume(room, Outbox(), token, retained - 1)["seat"] == "A"
        assert room.deadline == retained
        assert resume(room, Outbox(), token, retained) == "unavailable"


@pytest.mark.asyncio
async def test_waiting_disconnect_and_expiry_win_at_the_boundary(match):
    room, clock, a, b = match
    assert not room._dispatch(Disconnect(a), clock())
    reply = asyncio.get_running_loop().create_future()
    assert not room._dispatch(AdmissionRequest(b, reply), room.deadline)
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


@pytest.mark.asyncio
async def test_hockey_resume_fences_late_move_and_disconnect_after_goal():
    clock = Clock()
    a, b = Outbox(), Outbox()
    room = Room(MATCH_ID, "ABCD2345", a, game="hockey", clock=clock)
    token = room.seats["A"].token
    reply = asyncio.get_running_loop().create_future()
    room._dispatch(AdmissionRequest(b, reply), clock())
    assert isinstance(reply.result(), Accepted)
    for _ in range(510):
        if room.ready_rev is not None:
            ready = Ready(v=1, type="ready", match_id=MATCH_ID, rev=room.ready_rev)
            for peer in (a, b):
                room._dispatch(ReadyReply(peer, ready), clock())
            continue
        clock.now = room.deadline
        room._advance(clock())
        if room.board.a.score + room.board.b.score:
            break
    board = room.board
    assert board.a.score + board.b.score == 1
    room._dispatch(Disconnect(a), clock())
    assert room.phase == "PAUSED"
    clock.now += GRACE_SECONDS - 1
    first, latest = Outbox(), Outbox()
    for fresh in (first, latest):
        assert resume(room, fresh, token, clock())["seat"] == "A"
    assert first.replaced
    target = PaddleTarget(v=1, type="paddle", match_id=MATCH_ID, seq=1, x=200, y=620)
    room._dispatch(Input(latest, target), clock())
    room._dispatch(
        Input(first, target.model_copy(update={"seq": 2, "x": 300})), clock()
    )
    room._dispatch(Disconnect(first), clock())
    assert room.phase == "RUNNING" and room.seats["A"].connection is latest
    assert room.board == board and room.seats["A"].pending == target
    clock.now = room.deadline
    room._advance(clock())
    assert (await read(latest))["players"]["A"]["ack"] == 1
    assert (room.board.a.score, room.board.b.score) == (board.a.score, board.b.score)
