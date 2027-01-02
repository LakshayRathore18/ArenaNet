"""One task owns a room. Commands enter through a bounded queue."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from math import ceil
from secrets import compare_digest, token_urlsafe
from time import monotonic, perf_counter
from typing import Literal
from uuid import uuid4

from app import hockey
from app.game import Seat, is_reverse, new_game, step
from app.metrics import Metrics, lifecycle
from app.protocol import (
    ErrorReason,
    Game,
    MatchOutcome,
    PaddleTarget,
    Phase,
    Ready,
    SeatStatus,
    Turn,
    snapshot,
    welcome,
)

WAIT_SECONDS = 120.0
COUNTDOWN_SECONDS = 3.0
SYNC_TIMEOUT_SECONDS = 10.0
COUNTDOWN_LEAD_MS = 350
COUNTDOWN_UPDATE_SECONDS = 0.1
CHECK_STREAM_TICK = 6
MIN_SERVE_TICKS = 12
TICK_SECONDS = 0.1
GRACE_SECONDS = 10.0
PAUSE_BUDGET_SECONDS = 30.0
RETENTION_SECONDS = 30.0
COMMAND_CAPACITY = 32


class Outbox:
    """A connection's identity and its one pending snapshot."""

    def __init__(self) -> None:
        self._latest: asyncio.Queue[str | None] = asyncio.Queue(maxsize=1)
        self.replaced = False

    def publish(self, frame: str | None) -> bool:
        replaced = False
        if self._latest.full():
            replaced = self._latest.get_nowait() is not None
        self._latest.put_nowait(frame)
        return replaced

    async def receive(self) -> str | None:
        return await self._latest.get()

    def replace(self) -> None:
        self.replaced = True
        self.publish(None)


@dataclass
class PlayerSeat:
    connection: Outbox | None
    token: str
    ack: int = 0
    pending: Turn | PaddleTarget | None = None
    pending_since: float = 0.0
    absent_until: float | None = None


@dataclass(frozen=True)
class Accepted:
    welcome: str


@dataclass(frozen=True)
class AdmissionRequest:
    connection: Outbox
    reply: asyncio.Future[Accepted | ErrorReason]
    token: str | None = None


@dataclass(frozen=True)
class Input:
    connection: Outbox
    turn: Turn | PaddleTarget
    submitted_at: float = field(default_factory=perf_counter)


@dataclass(frozen=True)
class ReadyReply:
    connection: Outbox
    frame: Ready


@dataclass(frozen=True)
class RematchVote:
    connection: Outbox
    match_id: str


@dataclass(frozen=True)
class Disconnect:
    connection: Outbox


type Command = AdmissionRequest | Input | ReadyReply | RematchVote | Disconnect


class Room:
    def __init__(
        self,
        match_id: str,
        code: str,
        creator: Outbox,
        *,
        game: Game = "grid",
        clock: Callable[[], float] = monotonic,
        metrics: Metrics | None = None,
    ) -> None:
        self.match_id = match_id
        self.previous_match_id: str | None = None
        self.code = code
        self.clock = clock
        self.metrics = metrics if metrics is not None else Metrics()
        self.game = game
        self.tick_seconds = hockey.TICK_SECONDS if game == "hockey" else TICK_SECONDS
        self.board = hockey.new_rink() if game == "hockey" else new_game()
        self.phase: Phase = "WAITING"
        self.outcome: MatchOutcome | None = None
        self.rev = 0
        self.overruns = 0
        self.last_tick_lateness_seconds = 0.0
        self.interrupted: Literal["SYNCING", "COUNTDOWN", "RUNNING"] | None = None
        self.ready_rev: int | None = None
        self.requested_at = 0.0
        self.replies: dict[Seat, int] = {}
        self.delay_ms: dict[Seat, int] = {}
        self.next_update = 0.0
        self.countdown_left = 0.0
        self.paused_since = 0.0
        self.pause_used = 0.0
        self.rematch_ready: set[Seat] = set()
        self.commands: asyncio.Queue[Command] = asyncio.Queue(maxsize=COMMAND_CAPACITY)
        self._space_available = asyncio.Event()
        self._space_available.set()
        self.closed = asyncio.Event()
        now = self.clock()
        self.deadline = now + WAIT_SECONDS
        self.seats: dict[Seat, PlayerSeat] = {}
        self.created = self._claim("A", creator)
        self._publish(now)
        self._event("created")

    def _event(self, event: str, reason: str | None = None) -> None:
        lifecycle(event, self.match_id, self.phase, self.board.tick, reason)

    def _claim(self, seat: Seat, connection: Outbox) -> Accepted:
        player = PlayerSeat(connection, token_urlsafe(32))
        self.seats[seat] = player
        return self._welcome(seat, player)

    def _welcome(self, seat: Seat, player: PlayerSeat) -> Accepted:
        return Accepted(
            welcome(self.match_id, self.code, seat, player.token, player.ack)
        )

    def _resume(
        self, connection: Outbox, token: str, now: float
    ) -> Accepted | ErrorReason:
        for seat, player in self.seats.items():
            if compare_digest(player.token, token):
                if player.connection is not None:
                    player.connection.replace()
                # A fresh outbox is this binding's generation. Old commands keep the old object.
                player.connection = connection
                player.pending = None
                player.absent_until = None
                self.rematch_ready.discard(seat)
                self.replies.pop(seat, None)
                if self.phase == "PAUSED":
                    self._update_pause(now)
                else:
                    self._publish(now)
                self.metrics.totals["resumes"] += 1
                self._event("resumed")
                return self._welcome(seat, player)
        return "unavailable"

    def _find_seat(self, connection: Outbox) -> Seat | None:
        for seat, player in self.seats.items():
            if player.connection is connection:
                return seat
        return None

    def _publish(self, now: float, *, active_step: bool = False) -> None:
        self.rev += 1
        started = perf_counter()
        frame = snapshot(
            self.match_id,
            self.rev,
            self.phase,
            None
            if self.phase == "RUNNING"
            else ceil(max(0, self.deadline - now) * 1000),
            self.board,
            {
                seat: SeatStatus(player.connection is not None, player.ack)
                for seat, player in self.seats.items()
            },
            self.outcome,
            previous_match_id=self.previous_match_id,
            rematch_ready=tuple(sorted(self.rematch_ready)),
            ready_rev=self.ready_rev if self.phase in ("SYNCING", "RUNNING") else None,
            delay_ms=self.delay_ms if self.phase == "COUNTDOWN" else None,
        )
        if active_step:
            self.metrics.serialization_ms.observe(perf_counter() - started)
        for player in self.seats.values():
            if player.connection is not None and player.connection.publish(frame):
                self.metrics.totals["snapshots_replaced"] += 1

    def _finish(
        self, now: float, outcome: MatchOutcome, *, active_step: bool = False
    ) -> None:
        self.phase = "FINISHED"
        self.ready_rev = None
        self.outcome = outcome
        self.deadline = now + RETENTION_SECONDS
        for player in self.seats.values():
            player.pending = None
        self._publish(now, active_step=active_step)
        self.metrics.totals["completions"] += 1
        self._event("finished", outcome.reason)

    def _legal_input(self, seat: Seat, turn: Turn | PaddleTarget) -> bool:
        if isinstance(self.board, hockey.Rink):
            return isinstance(turn, PaddleTarget)
        if not isinstance(turn, Turn):
            return False
        player = self.board.a if seat == "A" else self.board.b
        return not is_reverse(player.direction, turn.dir)

    def _request_ready(self, now: float) -> None:
        self.ready_rev = self.rev + 1
        self.requested_at = now
        self.replies.clear()

    def _prepare_round(self, now: float, event: str) -> None:
        if self.game == "hockey":
            self.phase = "SYNCING"
            self.deadline = now + SYNC_TIMEOUT_SECONDS
            self.delay_ms.clear()
            self._request_ready(now)
        else:
            self.phase = "COUNTDOWN"
            self.deadline = now + COUNTDOWN_SECONDS
        self._publish(now)
        self._event(event)

    def _confirm_ready(self, seat: Seat, frame: Ready, now: float) -> None:
        if (
            self.phase not in ("SYNCING", "RUNNING")
            or frame.match_id != self.match_id
            or frame.rev != self.ready_rev
            or seat in self.replies
        ):
            return
        round_trip_ms = (now - self.requested_at) * 1000
        self.replies[seat] = round(round_trip_ms / 2)
        if len(self.replies) < 2:
            return
        self.ready_rev = None
        if self.phase == "RUNNING":
            return
        if not self.delay_ms:
            # First paint and closing the mobile keyboard can inflate the first trip.
            self.delay_ms = self.replies.copy()
            self._request_ready(now)
        else:
            for player, delay in self.replies.items():
                self.delay_ms[player] = min(
                    self.delay_ms[player], delay, COUNTDOWN_LEAD_MS
                )
            self.phase = "COUNTDOWN"
            self.deadline = now + COUNTDOWN_SECONDS + COUNTDOWN_LEAD_MS / 1000
            self.next_update = now + COUNTDOWN_UPDATE_SECONDS
        self._publish(now)

    def _vote_rematch(self, seat: Seat, match_id: str, now: float) -> None:
        if (
            self.phase != "FINISHED"
            or match_id != self.match_id
            or seat in self.rematch_ready
            or any(player.connection is None for player in self.seats.values())
        ):
            return
        self.rematch_ready.add(seat)
        if len(self.rematch_ready) < 2:
            self._publish(now)
            return

        self.previous_match_id = self.match_id
        self.match_id = str(uuid4())
        self.board = hockey.new_rink() if self.game == "hockey" else new_game()
        self.outcome = None
        self.interrupted = None
        self.countdown_left = self.paused_since = self.pause_used = 0.0
        self.rematch_ready.clear()
        for player in self.seats.values():
            player.ack = 0
            player.pending = None
            player.absent_until = None
        self._prepare_round(now, "rematched")

    def _update_pause(self, now: float) -> None:
        absences = [
            p.absent_until for p in self.seats.values() if p.absent_until is not None
        ]
        if absences:
            budget_end = self.paused_since + (PAUSE_BUDGET_SECONDS - self.pause_used)
            self.deadline = min(budget_end, *absences)
        else:
            assert self.interrupted is not None
            self.phase = self.interrupted
            self.interrupted = None
            self.pause_used += now - self.paused_since
            delay = (
                self.tick_seconds if self.phase == "RUNNING" else self.countdown_left
            )
            self.deadline = now + delay
            if self.ready_rev is not None:
                self._request_ready(now)
            self.next_update = now + COUNTDOWN_UPDATE_SECONDS
            self._event("unpaused")
        self._publish(now)

    def _pause(self, now: float, player: PlayerSeat) -> None:
        if self.phase in ("SYNCING", "COUNTDOWN", "RUNNING"):
            self.interrupted = self.phase
            self.countdown_left = self.deadline - now
            self.paused_since = now
            self.phase = "PAUSED"
            self._event("paused", "disconnect")
            for seat in self.seats.values():
                seat.pending = None
        player.absent_until = now + GRACE_SECONDS
        self._update_pause(now)

    def _wake_at(self) -> float:
        if self.game == "hockey" and self.phase == "COUNTDOWN":
            return min(self.next_update, self.deadline)
        return self.deadline

    def _advance(self, now: float) -> bool:
        if now < self.deadline:
            if now >= self._wake_at():
                self.next_update = now + COUNTDOWN_UPDATE_SECONDS
                self._publish(now)
            return True
        if self.phase in ("WAITING", "FINISHED"):
            return False
        if self.phase == "SYNCING" or (
            self.phase == "RUNNING"
            and self.ready_rev is not None
            and now - self.requested_at >= SYNC_TIMEOUT_SECONDS
        ):
            self._finish(now, MatchOutcome(None, "sync_timeout"))
            return True
        if self.phase == "PAUSED":
            winner = next(
                (
                    seat
                    for seat, player in self.seats.items()
                    if player.connection is not None
                ),
                None,
            )
            self._finish(
                now, MatchOutcome(winner, "forfeit" if winner else "abandoned")
            )
            return True
        if self.phase == "COUNTDOWN":
            self.phase = "RUNNING"
            self.deadline = now + self.tick_seconds
            self._publish(now)
            self._event("started")
            return True

        turns = {}
        targets = {}
        for seat, player in self.seats.items():
            pending = player.pending
            player.pending = None
            if pending is not None and self._legal_input(seat, pending):
                self.metrics.pending_ms.observe(perf_counter() - player.pending_since)
                if isinstance(pending, PaddleTarget):
                    targets[seat] = (pending.x, pending.y)
                else:
                    turns[seat] = pending.dir
                player.ack = pending.seq

        self.last_tick_lateness_seconds = now - self.deadline
        self.metrics.tick_lateness_ms.observe(self.last_tick_lateness_seconds)
        started = perf_counter()
        if isinstance(self.board, hockey.Rink):
            self.board = hockey.step(self.board, targets)
            if self.board.tick == CHECK_STREAM_TICK:
                self._request_ready(now)
            # Keep steering responsive even when the other screen hasn't drawn play.
            if self.ready_rev is not None and self.board.serve_ticks < MIN_SERVE_TICKS:
                self.board = replace(self.board, serve_ticks=MIN_SERVE_TICKS)
        else:
            self.board = step(self.board, turns)
        self.metrics.step_ms.observe(perf_counter() - started)
        self.metrics.totals["turns_consumed"] += len(turns) + len(targets)
        if self.board.outcome is not None:
            self._finish(
                now,
                MatchOutcome(self.board.outcome.winner, self.board.outcome.reason),
                active_step=True,
            )
        else:
            self.deadline += self.tick_seconds
            if self.deadline <= now:
                self.overruns += 1
                self.metrics.totals["overruns"] += 1
                self.deadline = now + self.tick_seconds
            self._publish(now, active_step=True)
        return True

    def _dispatch(self, command: Command, now: float) -> bool:
        if isinstance(command, Input):
            self.metrics.input_dispatch_ms.observe(
                perf_counter() - command.submitted_at
            )
        if not self._advance(now):
            self._reject_admission(command)
            return False
        if isinstance(command, AdmissionRequest):
            if not command.reply.done():
                if command.token is not None:
                    command.reply.set_result(
                        self._resume(command.connection, command.token, now)
                    )
                elif self.phase == "WAITING":
                    accepted = self._claim("B", command.connection)
                    self._prepare_round(now, "joined")
                    command.reply.set_result(accepted)
                else:
                    command.reply.set_result("full")
            return True

        seat = self._find_seat(command.connection)
        if seat is None:
            if isinstance(command, Input):
                self.metrics.totals["turns_rejected"] += 1
            return True
        player = self.seats[seat]
        if isinstance(command, Disconnect):
            if self.phase == "WAITING":
                return False
            player.connection = None
            if self.phase == "FINISHED":
                self.rematch_ready.discard(seat)
                self._publish(now)
            else:
                self._pause(now, player)
        elif isinstance(command, ReadyReply):
            self._confirm_ready(seat, command.frame, now)
        elif isinstance(command, RematchVote):
            self._vote_rematch(seat, command.match_id, now)
        else:
            turn = command.turn
            last = player.pending.seq if player.pending is not None else player.ack
            if (
                self.phase == "RUNNING"
                and (
                    turn.match_id == self.match_id
                    or (turn.match_id is None and self.previous_match_id is None)
                )
                and turn.seq > last
                and self._legal_input(seat, turn)
            ):
                if player.pending is not None and isinstance(turn, PaddleTarget):
                    self.metrics.totals["targets_replaced"] += 1
                player.pending_since = perf_counter()
                player.pending = turn
            else:
                self.metrics.totals["turns_rejected"] += 1
        return True

    @staticmethod
    def _reject_admission(command: Command) -> None:
        if isinstance(command, AdmissionRequest) and not command.reply.done():
            command.reply.set_result("unavailable")

    def _submit(self, command: Command) -> bool:
        if self.closed.is_set():
            return False
        try:
            self.commands.put_nowait(command)
        except asyncio.QueueFull:
            return False
        self.metrics.command_queue_peak = max(
            self.metrics.command_queue_peak, self.commands.qsize()
        )
        if self.commands.full():
            self._space_available.clear()
        return True

    async def admit(
        self, connection: Outbox, *, token: str | None = None
    ) -> Accepted | ErrorReason:
        reply = asyncio.get_running_loop().create_future()
        if self._submit(AdmissionRequest(connection, reply, token)):
            return await reply
        return "unavailable" if self.closed.is_set() else "busy"

    def turn(self, connection: Outbox, turn: Turn | PaddleTarget) -> bool:
        return self._submit(Input(connection, turn))

    def ready(self, connection: Outbox, frame: Ready) -> bool:
        return self._submit(ReadyReply(connection, frame))

    def vote_rematch(self, connection: Outbox, match_id: str) -> bool:
        return self._submit(RematchVote(connection, match_id))

    async def disconnect(self, connection: Outbox) -> None:
        if self._find_seat(connection) is None:
            return
        command = Disconnect(connection)
        # Leave backpressure on the socket handler and wake it if the room ends.
        while not self.closed.is_set() and not self._submit(command):
            await self._space_available.wait()

    def close(self) -> None:
        if not self.closed.is_set():
            self._event("retired")
        self.closed.set()
        self._space_available.set()
        for player in self.seats.values():
            if player.connection is not None:
                player.connection.publish(None)
        self.seats.clear()
        while not self.commands.empty():
            self._reject_admission(self.commands.get_nowait())

    async def run(self) -> None:
        try:
            while self._advance(self.clock()):
                try:
                    async with asyncio.timeout(max(0, self._wake_at() - self.clock())):
                        command = await self.commands.get()
                except TimeoutError:
                    continue
                self._space_available.set()
                if not self._dispatch(command, self.clock()):
                    break
        finally:
            self.close()
