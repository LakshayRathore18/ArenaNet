import asyncio
import json

import pytest
from starlette.websockets import WebSocket, WebSocketDisconnect

from app import gateway
from app.metrics import Metrics
from app.protocol import PaddleTarget, Ready, Turn
from app.registry import Registry
from app.room import COMMAND_CAPACITY, Accepted, Outbox, Room

ORIGIN = "http://127.0.0.1:8000"
TURN = Turn(v=1, type="turn", seq=1, dir="E")


class LocalSocket:
    def __init__(self):
        self.incoming = asyncio.Queue()
        self.outgoing = asyncio.Queue()
        self.block_snapshots = False
        self.blocked = asyncio.Event()
        self.socket = WebSocket(
            {"type": "websocket", "headers": [(b"origin", ORIGIN.encode())]},
            self.incoming.get,
            self._send,
        )
        self.incoming.put_nowait({"type": "websocket.connect"})

    async def _send(self, message):
        if (
            self.block_snapshots
            and message["type"] == "websocket.send"
            and json.loads(message["text"])["type"] == "snapshot"
        ):
            self.blocked.set()
            await asyncio.Future()
        self.outgoing.put_nowait(message)

    def send(self, text):
        self.incoming.put_nowait({"type": "websocket.receive", "text": text})

    def disconnect(self):
        self.incoming.put_nowait({"type": "websocket.disconnect", "code": 1000})

    async def receive(self):
        return await asyncio.wait_for(self.outgoing.get(), 2)


async def read(peer):
    return json.loads(await asyncio.wait_for(peer.receive(), 2))


@pytest.mark.asyncio
async def test_pending_snapshot_skips_transport_after_reader_observes_disconnect():
    local = LocalSocket()
    await local.socket.accept()
    await local.receive()
    local.disconnect()
    assert (await local.socket.receive())["type"] == "websocket.disconnect"

    metrics = Metrics()
    with pytest.raises(WebSocketDisconnect):
        await gateway._send(local.socket, "{}", metrics)
    assert local.outgoing.empty()
    assert metrics.totals["messages_sent"] == 0


async def reach_countdown(room, a, b):
    frame = await read(b)
    if room.game == "hockey":
        for _ in range(2):
            reply = Ready(
                v=1, type="ready", match_id=room.match_id, rev=frame["ready_rev"]
            )
            assert room.ready(a, reply) and room.ready(b, reply)
            frame = await read(b)
    assert frame["phase"] == "COUNTDOWN"


def move(room, seq):
    if room.game == "grid":
        return TURN
    return PaddleTarget(
        v=1, type="paddle", match_id=room.match_id, seq=seq, x=250, y=620
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("game", ["grid", "hockey"])
async def test_blocked_sender_cannot_fill_outbox_or_stall_another_room(
    monkeypatch, game
):
    monkeypatch.setattr(gateway, "SEND_SECONDS", 1.0)
    now = 0.0
    registry = Registry(clock=lambda: now)
    handler = gateway.Gateway(registry, frozenset({ORIGIN}))
    slow = LocalSocket()
    task = asyncio.create_task(handler.handle(slow.socket))
    try:
        slow.send(json.dumps({"v": 1, "type": "create", "game": game}))
        assert (await slow.receive())["type"] == "websocket.accept"
        created = json.loads((await slow.receive())["text"])
        assert json.loads((await slow.receive())["text"])["phase"] == "WAITING"
        match = registry.find(created["code"])
        a = match.seats["A"].connection
        b = Outbox()
        slow.block_snapshots = True
        assert isinstance(await match.admit(b), Accepted)
        await asyncio.wait_for(slow.blocked.wait(), 2)

        c, d = Outbox(), Outbox()
        healthy = registry.create(c, game)
        assert isinstance(await healthy.admit(d), Accepted)
        await reach_countdown(healthy, c, d)
        await reach_countdown(match, a, b)
        await read(c)
        pending = a._latest.qsize()
        replaced = registry.metrics.totals["snapshots_replaced"]
        now = match.deadline
        for tick in range(5):
            assert match.turn(b, move(match, tick + 1)) and healthy.turn(
                c, move(healthy, tick + 1)
            )
            state = await read(d)
            assert state == await read(c)
            assert (await read(b))["tick"] == state["tick"] == tick
            if game == "hockey":
                assert state["players"]["A"]["ack"] == tick
            assert a._latest.qsize() == 1
            now = match.deadline
        assert registry.metrics.totals["snapshots_replaced"] - replaced == 4 + pending

        assert (await slow.receive())["code"] == 1013
        await asyncio.wait_for(task, 2)
        paused = await read(b)
        assert paused["phase"] == "PAUSED" and paused["tick"] == 5
        assert healthy.turn(c, move(healthy, 6))
        healthy_frame = await read(d)
        assert healthy_frame["tick"] == 5 and healthy_frame["phase"] == "RUNNING"
        assert registry.metrics.totals["send_timeouts"] == 1
        if game == "hockey":
            assert healthy_frame["players"]["A"]["ack"] == 5
            restored = Outbox()
            assert isinstance(
                await match.admit(restored, token=created["token"]), Accepted
            )
            resumed = await read(restored)
            assert resumed["phase"] == "RUNNING" and resumed["tick"] == paused["tick"]
            assert resumed["puck"] == paused["puck"]
    finally:
        await registry.shutdown()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    assert handler.open_sockets == 0 and not registry.rooms and not registry._tasks
    assert not {"ws-writer", "ws-reader"} & {t.get_name() for t in asyncio.all_tasks()}


@pytest.mark.asyncio
async def test_full_room_rejects_admission_and_turn_at_the_bound():
    a = Outbox()
    room = Room("match", "ABCD2345", a, clock=lambda: 0.0)
    for _ in range(COMMAND_CAPACITY):
        assert room.turn(a, TURN)
    assert await room.admit(Outbox()) == "busy"
    local = LocalSocket()
    await local.socket.accept()
    local.send('{"v":1,"type":"turn","seq":1,"dir":"E"}')
    with pytest.raises(gateway.Rejected) as exc:
        await asyncio.wait_for(gateway._read(local.socket, room, a), 2)
    assert exc.value.reason == "busy" and exc.value.close_code == 1013
    assert room.commands.qsize() == COMMAND_CAPACITY
    # Keep the owner stopped until disconnect has to wait for queue space.
    started = asyncio.Event()

    async def disconnect():
        started.set()
        await room.disconnect(a)

    waiter = asyncio.create_task(disconnect())
    now = 0.0
    registry = Registry(clock=lambda: now)
    try:
        await started.wait()
        assert not waiter.done()
        c, d = Outbox(), Outbox()
        other = registry.create(c, "hockey")
        assert isinstance(await other.admit(d), Accepted)
        await reach_countdown(other, c, d)
        for tick in range(2):
            now = other.deadline
            assert other.turn(c, move(other, tick + 1))
            frame = await read(d)
        assert frame["players"]["A"]["ack"] == 1
        assert room.commands.full() and not waiter.done()
        await asyncio.wait_for(room.run(), 2)
        await asyncio.wait_for(waiter, 2)
        assert room.closed.is_set() and room.commands.empty() and not room.seats
    finally:
        room.close()
        waiter.cancel()
        await asyncio.gather(waiter, return_exceptions=True)
        await registry.shutdown()


@pytest.mark.asyncio
async def test_malformed_flood_cancelled_handshake_and_active_shutdown():
    registry = Registry()
    handler = gateway.Gateway(registry, frozenset({ORIGIN}))
    malformed, idle, active, other = (LocalSocket() for _ in range(4))
    sockets = (malformed, idle, active, other)
    tasks = [asyncio.create_task(handler.handle(local.socket)) for local in sockets]
    try:
        for local in sockets:
            assert (await local.receive())["type"] == "websocket.accept"
        for _ in range(64):
            malformed.send('{"v":1,"type":"turn","seq":true,"dir":"E"}')
        assert json.loads((await malformed.receive())["text"])["reason"] == "invalid"
        assert (await malformed.receive())["code"] == 1008
        await asyncio.wait_for(tasks[0], 2)
        assert malformed.incoming.qsize() == 63 and not registry.rooms

        tasks[1].cancel()
        with pytest.raises(asyncio.CancelledError):
            await tasks[1]
        assert handler.open_sockets == 2 and not registry.rooms

        active.send('{"v":1,"type":"create"}')
        created = json.loads((await active.receive())["text"])
        assert json.loads((await active.receive())["text"])["phase"] == "WAITING"
        other.send(json.dumps({"v": 1, "type": "join", "code": created["code"]}))
        assert json.loads((await other.receive())["text"])["type"] == "welcome"
        active.disconnect()
        await asyncio.wait_for(registry.shutdown(), 2)
        await asyncio.wait_for(asyncio.gather(*tasks[2:]), 2)
    finally:
        await registry.shutdown()
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    assert handler.open_sockets == 0 and not registry.rooms and not registry._tasks
    assert not {"ws-writer", "ws-reader"} & {t.get_name() for t in asyncio.all_tasks()}
