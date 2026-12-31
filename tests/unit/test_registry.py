import asyncio
import json
from uuid import UUID

import pytest
import pytest_asyncio

from app.protocol import CODE_ALPHABET, Turn
from app.registry import Registry
from app.room import Accepted, Outbox, Room


@pytest_asyncio.fixture
async def registry():
    registry = Registry()
    try:
        yield registry
    finally:
        await registry.shutdown()


@pytest.mark.asyncio
async def test_two_joiners_race_for_exactly_one_seat(registry):
    a, b, c = Outbox(), Outbox(), Outbox()
    room = registry.create(a)
    assert isinstance(room, Room)
    release = asyncio.Event()

    async def compete(peer):
        await release.wait()
        return await room.admit(peer)

    first = asyncio.create_task(compete(b))
    second = asyncio.create_task(compete(c))
    release.set()
    results = await asyncio.wait_for(asyncio.gather(first, second), 1)
    created = json.loads(room.created.welcome)
    (accepted,) = [result for result in results if isinstance(result, Accepted)]
    assert results.count("full") == 1
    joined = json.loads(accepted.welcome)
    assert created["seat"] == "A"
    assert joined["seat"] == "B"
    assert joined["token"] != created["token"]
    assert UUID(created["match_id"]).version == 4
    assert created["match_id"] == joined["match_id"]
    assert set(created["code"]) <= set(CODE_ALPHABET)
    assert len(created["code"]) == 8


@pytest.mark.asyncio
async def test_cancelled_join_does_not_claim_b():
    a, b, c = Outbox(), Outbox(), Outbox()
    room = Room("match", "ABCD2345", a)
    started = asyncio.Event()

    async def request():
        started.set()
        await room.admit(b)

    pending = asyncio.create_task(request())
    await started.wait()
    pending.cancel()
    with pytest.raises(asyncio.CancelledError):
        await pending

    owner = asyncio.create_task(room.run())
    try:
        assert isinstance(await asyncio.wait_for(room.admit(c), 1), Accepted)
        assert room.seats["B"].connection is c
    finally:
        owner.cancel()
        await asyncio.gather(owner, return_exceptions=True)


@pytest.mark.asyncio
async def test_code_collision_capacity_and_distinct_boards():
    codes = iter(("ABCD2345", "ABCD2345", "EFGH6789"))
    registry = Registry(code_factory=codes.__next__, capacity=2)
    try:
        one = registry.create(Outbox())
        two = registry.create(Outbox())
        assert isinstance(one, Room)
        assert isinstance(two, Room)
        assert registry.find(one.code) is one
        assert registry.find(two.code) is two
        assert one.match_id != two.match_id
        assert one.board is not two.board
        assert one.board == two.board
        assert registry.create(Outbox()) == "busy"
    finally:
        # Shutdown cancels both tasks even before their first turn on the event loop.
        await registry.shutdown()
    assert one.closed.is_set() and two.closed.is_set()
    assert registry.rooms == {}
    assert registry.create(Outbox()) == "busy"


@pytest.mark.asyncio
async def test_expiry_and_stale_task_cannot_remove_replacement():
    now = 0.0
    registry = Registry(clock=lambda: now, code_factory=lambda: "ABCD2345")
    try:
        a = Outbox()
        old = registry.create(a)
        assert isinstance(old, Room)
        assert registry.find("UNKNOWN2") is None
        assert registry.create(Outbox()) == "busy"  # Exhaust the bounded code retry.
        now = old.deadline
        assert await asyncio.wait_for(old.admit(Outbox()), 1) == "unavailable"
        assert registry.find(old.code) is None
        assert old.code not in registry.rooms
        replacement = registry.create(Outbox())
        assert isinstance(replacement, Room)

        # Replay cleanup after reuse of the invite.
        registry._remove(old)
        assert registry.find(replacement.code) is replacement
        assert not old.turn(a, Turn(v=1, type="turn", seq=1, dir="N"))
    finally:
        await registry.shutdown()
