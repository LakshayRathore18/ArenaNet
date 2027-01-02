"""Translate WebSocket traffic into room commands."""

import asyncio
from time import monotonic, perf_counter

from fastapi import WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState

from app.metrics import Metrics
from app.protocol import (
    Create,
    ErrorReason,
    FrameError,
    Join,
    PaddleTarget,
    Ready,
    Rematch,
    Request,
    Resume,
    Turn,
    error,
    parse_frame,
)
from app.registry import Registry
from app.room import Outbox, Room

CONNECTION_CAPACITY = 256
HANDSHAKE_SECONDS = 5.0
SEND_SECONDS = 2.0
COMMANDS_PER_SECOND = 30
REPLACED_CLOSE_CODE = 4001


class Rejected(Exception):
    def __init__(self, reason: ErrorReason, close_code: int = 1008) -> None:
        super().__init__(reason)
        self.reason = reason
        self.close_code = close_code


async def _receive(socket: WebSocket) -> Request:
    message = await socket.receive()
    if message["type"] == "websocket.disconnect":
        raise WebSocketDisconnect(message["code"])
    try:
        return parse_frame(message.get("text"))
    except FrameError as exc:
        raise Rejected("invalid", exc.close_code) from None


async def _send(socket: WebSocket, frame: str, metrics: Metrics) -> None:
    if socket.client_state == WebSocketState.DISCONNECTED:
        raise WebSocketDisconnect()
    async with asyncio.timeout(SEND_SECONDS):
        started = perf_counter()
        try:
            await socket.send_text(frame)
        finally:
            metrics.send_ms.observe(perf_counter() - started)
    metrics.totals["messages_sent"] += 1
    metrics.totals["payload_bytes_sent"] += len(frame.encode("utf-8"))


async def _write(
    socket: WebSocket, peer: Outbox, welcome: str, metrics: Metrics
) -> None:
    await _send(socket, welcome, metrics)
    while (frame := await peer.receive()) is not None:
        await _send(socket, frame, metrics)
        metrics.totals["snapshots_sent"] += 1


async def _read(socket: WebSocket, room: Room, peer: Outbox) -> None:
    totals = room.metrics.totals
    window_end = monotonic() + 1.0
    commands = 0
    while True:
        frame = await _receive(socket)
        if peer.replaced:
            return
        if not isinstance(frame, (Turn, PaddleTarget, Ready, Rematch)):
            raise Rejected("invalid")
        if isinstance(frame, (Turn, PaddleTarget)):
            totals["turns_received"] += 1
        now = monotonic()
        if now >= window_end:
            window_end = now + 1.0
            commands = 0
        commands += 1
        if commands > COMMANDS_PER_SECOND:
            if isinstance(frame, (Turn, PaddleTarget)):
                totals["turns_rejected"] += 1
            raise Rejected("rate_limited", 1013)
        if isinstance(frame, Ready):
            submitted = room.ready(peer, frame)
        elif isinstance(frame, Rematch):
            submitted = room.vote_rematch(peer, frame.match_id)
        else:
            submitted = room.turn(peer, frame)
        if not submitted:
            if isinstance(frame, (Turn, PaddleTarget)):
                totals["turns_rejected"] += 1
            if room.closed.is_set():
                return
            raise Rejected("busy", 1013)


async def _exchange(socket: WebSocket, room: Room, peer: Outbox, welcome: str) -> None:
    writer = asyncio.create_task(
        _write(socket, peer, welcome, room.metrics), name="ws-writer"
    )
    reader = asyncio.create_task(_read(socket, room, peer), name="ws-reader")
    tasks = (reader, writer)
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in tasks:
            if task in done:
                task.result()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


class Gateway:
    def __init__(self, registry: Registry, allowed_origins: frozenset[str]) -> None:
        self.registry = registry
        self.allowed_origins = allowed_origins
        self.open_sockets = 0

    async def handle(self, socket: WebSocket) -> None:
        metrics = self.registry.metrics
        origins = socket.headers.getlist("origin")
        if len(origins) != 1 or origins[0] not in self.allowed_origins:
            metrics.admissions["origin"] += 1
            await socket.close(code=1008)
            return
        if not self.registry.accepting or self.open_sockets >= CONNECTION_CAPACITY:
            metrics.admissions["busy"] += 1
            await socket.close(code=1013)
            return

        self.open_sockets += 1
        close_code = 1000
        cause = "normal"
        peer = Outbox()
        try:
            await socket.accept()
            await self._play(socket, peer)
        except Rejected as exc:
            close_code = exc.close_code
            cause = {"busy": "overload", "rate_limited": "rate_limited"}.get(
                exc.reason, "invalid"
            )
            try:
                await _send(socket, error(exc.reason), metrics)
            except TimeoutError:
                metrics.totals["send_timeouts"] += 1
            except (WebSocketDisconnect, OSError):
                pass
        except TimeoutError:
            close_code = 1013
            cause = "send_timeout"
            metrics.totals["send_timeouts"] += 1
        except WebSocketDisconnect as exc:
            if exc.code == 1012:
                cause = "shutdown"
            elif exc.code not in (1000, 1001):
                cause = "transport"
        except OSError:
            cause = "transport"
        except asyncio.CancelledError:
            cause = "cancelled"
            raise
        finally:
            try:
                if (
                    socket.client_state
                    == socket.application_state
                    == WebSocketState.CONNECTED
                ):
                    async with asyncio.timeout(SEND_SECONDS):
                        await socket.close(
                            code=REPLACED_CLOSE_CODE if peer.replaced else close_code
                        )
            except (TimeoutError, WebSocketDisconnect, OSError):
                pass
            finally:
                self.open_sockets -= 1
                metrics.disconnects["replaced" if peer.replaced else cause] += 1

    async def _play(self, socket: WebSocket, peer: Outbox) -> None:
        metrics = self.registry.metrics
        room = None
        try:
            try:
                async with asyncio.timeout(HANDSHAKE_SECONDS):
                    frame = await _receive(socket)
                    if isinstance(frame, Create):
                        created = self.registry.create(peer, frame.game)
                        if not isinstance(created, Room):
                            raise Rejected(created, 1013)
                        room = created
                        accepted = room.created
                    elif isinstance(frame, (Join, Resume)):
                        room = self.registry.find(frame.code)
                        if room is None or room.game != frame.game:
                            raise Rejected("unavailable")
                        token = frame.token if isinstance(frame, Resume) else None
                        result = await room.admit(peer, token=token)
                        if isinstance(result, str):
                            raise Rejected(result, 1013 if result == "busy" else 1008)
                        accepted = result
                    else:
                        raise Rejected("invalid")
            except TimeoutError:
                metrics.admissions["timeout"] += 1
                metrics.totals["admission_timeouts"] += 1
                raise Rejected("invalid") from None
            except Rejected as exc:
                metrics.admissions[exc.reason] += 1
                raise
            except (WebSocketDisconnect, OSError, asyncio.CancelledError):
                metrics.admissions["closed"] += 1
                raise
            metrics.admissions["accepted"] += 1
            await _exchange(socket, room, peer, accepted.welcome)
        finally:
            if room is not None:
                await room.disconnect(peer)
