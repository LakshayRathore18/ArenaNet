"""Opt-in loopback tests against a separate, single-worker Uvicorn process."""

import asyncio
import json
import os
import re
import sys
from contextlib import AsyncExitStack
from pathlib import Path
from time import perf_counter

import pytest
import pytest_asyncio
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidStatus

from tools.load import read_metrics

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(
        os.getenv("ARENA_RUN_LIVE") != "1", reason="requires loopback sockets"
    ),
]

# Let the child bind port zero and pass its own listener to Uvicorn. A newline on
# stdin requests normal shutdown on both Windows and Linux.
SERVER = """
import os
import socket
import sys
from threading import Thread

import uvicorn

with socket.socket() as listener:
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    os.environ["ARENA_ALLOWED_ORIGINS"] = f"http://127.0.0.1:{port}"
    from app.main import app

    if os.getenv("ARENA_RUN_SOAK") == "1":
        import asyncio
        import gc
        import tracemalloc

        tracemalloc.start()

        @app.get("/test-retirement")
        async def retirement():
            registry = app.state.gateway.registry
            before, peak = tracemalloc.get_traced_memory()
            gc.collect()
            return dict(tasks=len(asyncio.all_tasks()), owners=len(registry._tasks),
                        rooms=len(registry.rooms), sockets=app.state.gateway.open_sockets,
                        allocated=before, retained=tracemalloc.get_traced_memory()[0], peak=peak)

    class TestServer(uvicorn.Server):
        async def startup(self, sockets=None):
            await super().startup(sockets)
            if self.started:
                print(f"PORT {port}", flush=True)

    server = TestServer(uvicorn.Config(
        app, workers=1, ws="websockets", ws_max_size=512, ws_max_queue=16,
        ws_ping_interval=5, ws_ping_timeout=5, access_log=False,
        timeout_graceful_shutdown=2,
    ))

    def stop():
        sys.stdin.readline()
        server.should_exit = True

    Thread(target=stop, daemon=True).start()
    server.run(sockets=[listener])
    gateway = app.state.gateway
    assert not gateway.registry.rooms
    assert not gateway.registry._tasks
    assert gateway.open_sockets == 0 and not app.state.ready
"""


@pytest_asyncio.fixture
async def live_server(tmp_path):
    log = tmp_path / "uvicorn.log"
    with log.open("wb") as stream:
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-u",
            "-c",
            SERVER,
            cwd=Path(__file__).resolve().parents[2],
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=stream,
        )

    async def stop():
        if process.returncode is None:
            process.stdin.write(b"\n")
            await process.stdin.drain()
        await asyncio.wait_for(process.wait(), 8)
        output = log.read_text(encoding="utf-8", errors="replace")
        assert process.returncode == 0, output
        assert "Application shutdown complete" in output, output
        assert "ERROR" not in output, output

    try:
        port_line = await asyncio.wait_for(process.stdout.readline(), 8)
        port_match = re.fullmatch(rb"PORT (\d+)\r?\n", port_line)
        assert port_match, log.read_text(encoding="utf-8", errors="replace")
        address = "127.0.0.1:" + port_match.group(1).decode()
        url = f"ws://{address}/ws"
        origin = f"http://{address}"
        yield url, origin, stop
    finally:
        try:
            await stop()
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()


async def send(ws, kind, **fields):
    await ws.send(json.dumps({"v": 1, "type": kind, **fields}))


async def receive(ws):
    return json.loads(await asyncio.wait_for(ws.recv(), 8))


async def reject_join(url, origin, code, reason):
    async with connect(url, origin=origin, proxy=None) as ws:
        await send(ws, "join", code=code)
        assert await receive(ws) == {"v": 1, "type": "error", "reason": reason}
        with pytest.raises(ConnectionClosed) as exc:
            await asyncio.wait_for(ws.recv(), 3)
        assert exc.value.rcvd.code == 1008


async def collect(ws, until):
    states = {}
    while True:
        state = await receive(ws)
        assert state["type"] == "snapshot"
        assert state["rev"] > max(states, default=0)
        assert "token" not in state and "code" not in state
        states[state["rev"]] = state
        if state["phase"] == until:
            return states


async def play_pair(a, b, sync, a_dir, b_dir, winner):
    await send(a, "create")
    created = await receive(a)
    assert created["type"] == "welcome" and created["seat"] == "A"
    assert (await receive(a))["phase"] == "WAITING"

    await send(b, "join", code=created["code"])
    joined = await receive(b)
    assert joined["type"] == "welcome" and joined["seat"] == "B"
    assert created["match_id"] == joined["match_id"]
    assert created["token"] != joined["token"]

    early_a, early_b = await asyncio.gather(
        collect(a, "RUNNING"), collect(b, "RUNNING")
    )
    await sync.wait()
    await asyncio.gather(
        send(a, "turn", seq=1, dir=a_dir), send(b, "turn", seq=1, dir=b_dir)
    )
    late_a, late_b = await asyncio.gather(
        collect(a, "FINISHED"), collect(b, "FINISHED")
    )

    views_a, views_b = early_a | late_a, early_b | late_b
    shared = views_a.keys() & views_b.keys()
    assert any(views_a[rev]["phase"] == "RUNNING" for rev in shared)
    assert all(views_a[rev] == views_b[rev] for rev in shared)
    assert all(
        state["match_id"] == created["match_id"]
        for state in (*views_a.values(), *views_b.values())
    )
    final = views_a[max(views_a)]
    assert final == views_b[max(views_b)]
    assert final["outcome"] == {"winner": winner, "reason": "collision"}
    for seat, direction in (("A", a_dir), ("B", b_dir)):
        assert final["players"][seat]["dir"] == direction
        assert final["players"][seat]["ack"] == 1
    return created["code"], created["match_id"]


async def test_two_live_matches_agree_and_expire(live_server):
    url, origin, _ = live_server
    async with AsyncExitStack() as stack:
        clients = [
            await stack.enter_async_context(connect(url, origin=origin, proxy=None))
            for _ in range(4)
        ]
        sync = asyncio.Barrier(2)
        async with asyncio.timeout(12):
            one, two = await asyncio.gather(
                play_pair(*clients[:2], sync, "N", "W", "B"),
                play_pair(*clients[2:], sync, "E", "S", "A"),
            )
        assert one[0] != two[0] and one[1] != two[1]
        await reject_join(url, origin, one[0], "full")
        await asyncio.wait_for(
            asyncio.gather(*(ws.wait_closed() for ws in clients)), 34
        )
        await asyncio.gather(
            *(reject_join(url, origin, code, "unavailable") for code, _ in (one, two))
        )


async def test_live_transport_rejection_and_active_shutdown(live_server):
    url, origin, stop = live_server
    with pytest.raises(InvalidStatus) as exc:
        async with connect(url, proxy=None):
            pytest.fail("negotiated a WebSocket without Origin")
    assert exc.value.response.status_code == 403

    async with connect(url, origin=origin, proxy=None, compression=None) as ws:
        await ws.send(["a" * 256, "é" * 129])
        with pytest.raises(ConnectionClosed) as exc:
            await asyncio.wait_for(ws.recv(), 3)
        assert exc.value.rcvd.code == 1009

    async with connect(url, origin=origin, proxy=None) as waiting:
        await send(waiting, "create")
        assert (await receive(waiting))["type"] == "welcome"
        assert (await receive(waiting))["phase"] == "WAITING"
        await stop()
        with pytest.raises(ConnectionClosed) as exc:
            await asyncio.wait_for(waiting.recv(), 3)
        assert exc.value.rcvd.code == 1012


async def test_live_resume_restores_board_and_closes_replaced_socket(live_server):
    url, origin, _ = live_server
    async with AsyncExitStack() as stack:
        a, b, fresh, latest = [
            await stack.enter_async_context(connect(url, origin=origin, proxy=None))
            for _ in range(4)
        ]
        await send(a, "create")
        welcome = await receive(a)
        fields = {key: welcome[key] for key in ("code", "token")}
        await send(b, "join", code=fields["code"])
        assert (await receive(b))["seat"] == "B"
        await collect(b, "RUNNING")
        closed_at = perf_counter()
        await a.close()
        paused = await collect(b, "PAUSED")
        pause_seen = perf_counter()
        frozen = paused[max(paused)]
        resume_started = perf_counter()
        await send(fresh, "resume", **fields)
        assert await receive(fresh) == welcome
        restored = await receive(fresh)
        assert restored["phase"] == "RUNNING"
        assert restored["tick"] == frozen["tick"]
        assert restored["occupied"] == frozen["occupied"]
        print(
            json.dumps(
                {
                    "case": "explicit_close",
                    "close_to_pause_received_ms": (pause_seen - closed_at) * 1000,
                    "resume_to_snapshot_ms": (perf_counter() - resume_started) * 1000,
                    "grace_at_detection_ms": frozen["remaining_ms"],
                }
            )
        )
        await send(latest, "resume", **fields)
        assert await receive(latest) == welcome
        await asyncio.wait_for(fresh.wait_closed(), 3)
        assert fresh.close_code == 4001
        state = await receive(latest)
        assert state["players"]["A"]["connected"] and state["phase"] == "RUNNING"


async def test_live_heartbeat_starts_grace_for_a_silent_receiver(live_server):
    url, origin, _ = live_server
    async with connect(url, origin=origin, proxy=None, ping_interval=None) as a:
        await send(a, "create")
        created = await receive(a)
        assert (await receive(a))["phase"] == "WAITING"
        silent_since = perf_counter()
        a.transport.pause_reading()
        try:
            # Let the first ping go unanswered while there is no board to advance.
            await asyncio.sleep(7)
            async with connect(url, origin=origin, proxy=None) as b:
                await send(b, "join", code=created["code"])
                assert (await receive(b))["seat"] == "B"
                states = await collect(b, "PAUSED")
                paused = states[max(states)]
                detected = perf_counter() - silent_since
                assert 9 <= detected < 16
                assert 9999 <= paused["remaining_ms"] <= 10001
                assert not paused["players"]["A"]["connected"]
                assert paused["outcome"] is None
                resume_started = perf_counter()
                async with connect(url, origin=origin, proxy=None) as restored:
                    await send(
                        restored, "resume", code=created["code"], token=created["token"]
                    )
                    assert await receive(restored) == created
                    snapshot = await receive(restored)
                    assert snapshot["players"]["A"]["connected"]
                    assert snapshot["tick"] == paused["tick"]
                    print(
                        json.dumps(
                            {
                                "case": "silent_receiver",
                                "silence_to_pause_received_ms": detected * 1000,
                                "resume_to_snapshot_ms": (
                                    perf_counter() - resume_started
                                )
                                * 1000,
                                "grace_at_detection_ms": paused["remaining_ms"],
                            }
                        )
                    )
        finally:
            a.transport.resume_reading()
        await asyncio.wait_for(a.wait_closed(), 3)
        assert a.close_code == 1011


async def hockey_start(ws):
    ready = None
    while True:
        frame = await receive(ws)
        assert frame["type"] == "snapshot" and frame["game"] == "hockey"
        if frame["phase"] == "RUNNING":
            return frame
        if "ready_rev" in frame and frame["ready_rev"] != ready:
            ready = frame["ready_rev"]
            await send(ws, "ready", match_id=frame["match_id"], rev=ready)


async def test_live_hockey_trace(live_server):
    url, origin, _ = live_server
    async with (
        asyncio.timeout(15),
        connect(url, origin=origin, proxy=None) as a,
        connect(url, origin=origin, proxy=None) as b,
    ):
        await send(a, "create", game="hockey")
        host = await receive(a)
        await send(b, "join", game="hockey", code=host["code"])
        assert (await receive(b))["match_id"] == host["match_id"]
        await asyncio.gather(hockey_start(a), hockey_start(b))
        started = perf_counter()
        await send(a, "paddle", match_id=host["match_id"], seq=1, x=250, y=620)
        while True:
            frame = await receive(a)
            if frame["players"]["A"]["ack"] == 1:
                break
        elapsed = 1000 * (perf_counter() - started)
        assert (
            frame["match_id"] == host["match_id"] and frame["players"]["A"]["x"] == 250
        )
        # The other client should see the same authoritative movement.
        while True:
            other = await receive(b)
            if other["players"]["A"]["ack"] == 1:
                break
        assert other["match_id"] == frame["match_id"]
        assert other["players"]["A"] == frame["players"]["A"]
        stats = await asyncio.to_thread(read_metrics, origin + "/metrics")
        assert stats["turns_consumed"] == 1 and stats["targets_replaced"] == 0
        bounds = {}
        for name in ("input_dispatch_ms", "pending_ms", "send_ms"):
            histogram = stats[name]
            total = histogram["overflow"]
            assert total == 1 if name != "send_ms" else total >= 2
            bounds[name] = next(
                key for key, count in histogram.items() if count == total
            )
        print(
            json.dumps({"tick": frame["tick"], "ack_ms": elapsed, "upper_ms": bounds})
        )


async def idle_hockey_result(ws):
    ready = None
    while True:
        state = await receive(ws)
        if "ready_rev" in state and state["ready_rev"] != ready:
            ready = state["ready_rev"]
            await send(ws, "ready", match_id=state["match_id"], rev=ready)
        if state["phase"] == "FINISHED":
            assert state["outcome"]["reason"] == "goals"
            return state


@pytest.mark.skipif(
    os.getenv("ARENA_RUN_SOAK") != "1", reason="30-minute retirement test"
)
async def test_live_hockey_retirement_cycles(live_server):
    url, origin, _ = live_server
    started = perf_counter()
    cycles = 0
    while perf_counter() - started < 1800:
        async with (
            asyncio.timeout(45),
            connect(url, origin=origin, proxy=None) as a,
            connect(url, origin=origin, proxy=None) as b,
        ):
            await send(a, "create", game="hockey")
            host = await receive(a)
            await send(b, "join", game="hockey", code=host["code"])
            assert (await receive(b))["match_id"] == host["match_id"]
            await asyncio.gather(hockey_start(a), hockey_start(b))
            if cycles % 2 == 0:
                final, other = await asyncio.gather(
                    idle_hockey_result(a), idle_hockey_result(b)
                )
                assert final == other
            else:
                await a.close()
                await collect(b, "PAUSED")
        async with asyncio.timeout(48):
            while True:
                stats = await asyncio.to_thread(read_metrics, origin + "/metrics")
                if not stats["open_sockets"] and not sum(
                    stats["rooms_by_phase"].values()
                ):
                    break
                await asyncio.sleep(1)
        sample = await asyncio.to_thread(read_metrics, origin + "/test-retirement")
        assert sample["owners"] == sample["rooms"] == sample["sockets"] == 0
        cycles += 1
        print(
            json.dumps(
                dict(
                    cycle=cycles, elapsed_s=round(perf_counter() - started, 2), **sample
                )
            ),
            flush=True,
        )


@pytest.mark.skipif(
    os.getenv("ARENA_RUN_SOAK") != "1", reason="retirement measurement control"
)
async def test_live_idle_polling_control(live_server):
    _, origin, _ = live_server

    # Approximate each retirement wait's polling volume with no rooms or sockets.
    def poll(cycle):
        for _ in range(31 if cycle % 2 else 41):
            read_metrics(origin + "/metrics")
        return read_metrics(origin + "/test-retirement")

    async with asyncio.timeout(90):
        for cycle in range(1, 39):
            sample = await asyncio.to_thread(poll, cycle)
            assert sample["owners"] == sample["rooms"] == sample["sockets"] == 0
            if cycle in (1, 10, 20, 30, 38):
                print(json.dumps({"idle_cycle": cycle, **sample}))
