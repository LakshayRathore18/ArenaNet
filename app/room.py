"""One task owns a match. Commands enter through a bounded queue."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from math import ceil
from secrets import token_urlsafe
from time import monotonic

from app.game import Seat, is_reverse, new_game, step
from app.protocol import (
    ErrorReason,
    MatchOutcome,
    Phase,
    SeatStatus,
    Turn,
    snapshot,
    welcome,
)

WAIT_SECONDS = 120.0
COUNTDOWN_SECONDS = 3.0
TICK_SECONDS = 0.1
RETENTION_SECONDS = 30.0
COMMAND_CAPACITY = 32


class Outbox:
    """A connection's identity and its one pending snapshot."""

    def __init__(self) -> None:
        self._latest: asyncio.Queue[str | None] = asyncio.Queue(maxsize=1)

    def publish(self, frame: str | None) -> None:
        if self._latest.full():
            self._latest.get_nowait()
        self._latest.put_nowait(frame)

    async def receive(self) -> str | None:
        return await self._latest.get()


@dataclass
class PlayerSeat:
    connection: Outbox | None
    token: str
    ack: int = 0
    pending: Turn | None = None


@dataclass(frozen=True)
class Accepted:
    welcome: str


@dataclass(frozen=True)
class JoinRequest:
    connection: Outbox
    reply: asyncio.Future[Accepted | ErrorReason]


@dataclass(frozen=True)
class Input:
    connection: Outbox
    turn: Turn


@dataclass(frozen=True)
class Disconnect:
    connection: Outbox


type Command = JoinRequest | Input | Disconnect


class Room:
    def __init__(
        self,
        match_id: str,
        code: str,
        creator: Outbox,
        *,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        self.match_id = match_id
        self.code = code
        self.clock = clock
        self.board = new_game()
        self.phase: Phase = "WAITING"
        self.outcome: MatchOutcome | None = None
        self.rev = 0
        self.overruns = 0
        self.last_tick_lateness_seconds = 0.0
        self.commands: asyncio.Queue[Command] = asyncio.Queue(maxsize=COMMAND_CAPACITY)
        self._space_available = asyncio.Event()
        self._space_available.set()
        self.closed = asyncio.Event()
        now = self.clock()
        self.deadline = now + WAIT_SECONDS
        self.seats: dict[Seat, PlayerSeat] = {}
        self.created = self._claim("A", creator)
        self._publish(now)

    def _claim(self, seat: Seat, connection: Outbox) -> Accepted:
        token = token_urlsafe(32)
        self.seats[seat] = PlayerSeat(connection, token)
        return Accepted(welcome(self.match_id, self.code, seat, token, 0))

    def _find_seat(self, connection: Outbox) -> Seat | None:
        for seat, player in self.seats.items():
            if player.connection is connection:
                return seat
        return None

    def _publish(self, now: float) -> None:
        self.rev += 1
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
        )
        for player in self.seats.values():
            if player.connection is not None:
                player.connection.publish(frame)

    def _finish(self, now: float, outcome: MatchOutcome) -> None:
        self.phase = "FINISHED"
        self.outcome = outcome
        self.deadline = now + RETENTION_SECONDS
        for player in self.seats.values():
            player.pending = None
        self._publish(now)

    def _is_reverse(self, seat: Seat, turn: Turn) -> bool:
        player = self.board.a if seat == "A" else self.board.b
        return is_reverse(player.direction, turn.dir)

    def _advance(self, now: float) -> bool:
        if now < self.deadline:
            return True
        if self.phase in ("WAITING", "FINISHED"):
            return False
        if self.phase == "COUNTDOWN":
            self.phase = "RUNNING"
            self.deadline = now + TICK_SECONDS
            self._publish(now)
            return True

        turns = {}
        for seat, player in self.seats.items():
            pending = player.pending
            player.pending = None
            if pending is not None and not self._is_reverse(seat, pending):
                turns[seat] = pending.dir
                player.ack = pending.seq

        self.last_tick_lateness_seconds = now - self.deadline
        self.board = step(self.board, turns)
        if self.board.outcome is not None:
            self._finish(
                now, MatchOutcome(self.board.outcome.winner, self.board.outcome.reason)
            )
        else:
            self.deadline += TICK_SECONDS
            if self.deadline <= now:
                self.overruns += 1
                self.deadline = now + TICK_SECONDS
            self._publish(now)
        return True

    def _dispatch(self, command: Command, now: float) -> bool:
        if not self._advance(now):
            self._reject_join(command)
            return False
        if isinstance(command, JoinRequest):
            if not command.reply.done():
                if self.phase == "WAITING":
                    accepted = self._claim("B", command.connection)
                    self.phase = "COUNTDOWN"
                    self.deadline = now + COUNTDOWN_SECONDS
                    self._publish(now)
                    command.reply.set_result(accepted)
                else:
                    command.reply.set_result("full")
            return True

        seat = self._find_seat(command.connection)
        if seat is None:
            return True
        player = self.seats[seat]
        if isinstance(command, Disconnect):
            if self.phase == "WAITING":
                return False
            player.connection = None
            if self.phase == "FINISHED":
                self._publish(now)
            else:
                winner: Seat = "B" if seat == "A" else "A"
                self._finish(now, MatchOutcome(winner, "forfeit"))
        elif self.phase == "RUNNING":
            last = player.pending.seq if player.pending is not None else player.ack
            if command.turn.seq > last and not self._is_reverse(seat, command.turn):
                player.pending = command.turn
        return True

    @staticmethod
    def _reject_join(command: Command) -> None:
        if isinstance(command, JoinRequest) and not command.reply.done():
            command.reply.set_result("unavailable")

    def _submit(self, command: Command) -> bool:
        if self.closed.is_set():
            return False
        try:
            self.commands.put_nowait(command)
        except asyncio.QueueFull:
            return False
        if self.commands.full():
            self._space_available.clear()
        return True

    async def join(self, connection: Outbox) -> Accepted | ErrorReason:
        reply = asyncio.get_running_loop().create_future()
        if self._submit(JoinRequest(connection, reply)):
            return await reply
        return "unavailable" if self.closed.is_set() else "busy"

    def turn(self, connection: Outbox, turn: Turn) -> bool:
        return self._submit(Input(connection, turn))

    async def disconnect(self, connection: Outbox) -> None:
        if self._find_seat(connection) is None:
            return
        command = Disconnect(connection)
        # Leave backpressure on the socket handler and wake it if the room ends.
        while not self.closed.is_set() and not self._submit(command):
            await self._space_available.wait()

    def close(self) -> None:
        self.closed.set()
        self._space_available.set()
        for player in self.seats.values():
            if player.connection is not None:
                player.connection.publish(None)
        self.seats.clear()
        while not self.commands.empty():
            self._reject_join(self.commands.get_nowait())

    async def run(self) -> None:
        try:
            while self._advance(self.clock()):
                try:
                    async with asyncio.timeout(max(0, self.deadline - self.clock())):
                        command = await self.commands.get()
                except TimeoutError:
                    continue
                self._space_available.set()
                if not self._dispatch(command, self.clock()):
                    break
        finally:
            self.close()
