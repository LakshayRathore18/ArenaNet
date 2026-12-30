"""Strict inbound frames and JSON encoding for protocol v1."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from app import hockey
from app.game import WIDTH, Direction, GameState, Player, Seat

VERSION = 1
MAX_MESSAGE_BYTES = 512
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8
TOKEN_LENGTH = 43  # token_urlsafe(32) without padding
MAX_SEQUENCE = 2_147_483_647
type MatchId = Annotated[
    str, Field(pattern=r"^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$")
]

type Game = Literal["grid", "hockey"]
type Phase = Literal["WAITING", "SYNCING", "COUNTDOWN", "RUNNING", "PAUSED", "FINISHED"]
type ErrorReason = Literal["invalid", "unavailable", "full", "busy", "rate_limited"]


class ClientFrame(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    v: int = Field(ge=VERSION, le=VERSION)


class Create(ClientFrame):
    game: Game = "grid"
    type: Literal["create"]


class Join(ClientFrame):
    game: Game = "grid"
    type: Literal["join"]
    code: str = Field(pattern=rf"^[{CODE_ALPHABET}]{{{CODE_LENGTH}}}$")


class Resume(ClientFrame):
    game: Game = "grid"
    type: Literal["resume"]
    code: str = Field(pattern=rf"^[{CODE_ALPHABET}]{{{CODE_LENGTH}}}$")
    token: str = Field(pattern=rf"^[A-Za-z0-9_-]{{{TOKEN_LENGTH}}}$")


class Turn(ClientFrame):
    type: Literal["turn"]
    seq: int = Field(ge=1, le=MAX_SEQUENCE)
    dir: Direction
    match_id: MatchId | None = None


class PaddleTarget(ClientFrame):
    type: Literal["paddle"]
    seq: int = Field(ge=1, le=MAX_SEQUENCE)
    match_id: MatchId
    x: int = Field(ge=0, le=hockey.WIDTH)
    y: int = Field(ge=0, le=hockey.HEIGHT)


class Ready(ClientFrame):
    type: Literal["ready"]
    match_id: MatchId
    rev: int = Field(ge=1, le=MAX_SEQUENCE)


class Rematch(ClientFrame):
    type: Literal["rematch"]
    match_id: MatchId


type Request = Create | Join | Resume | Turn | PaddleTarget | Ready | Rematch

FRAME = TypeAdapter(Annotated[Request, Field(discriminator="type")])


class FrameError(Exception):
    def __init__(self, close_code: int = 1008) -> None:
        super().__init__("Invalid client frame")
        self.close_code = close_code


def parse_frame(text: str | None) -> Request:
    if text is None:
        raise FrameError()
    try:
        if len(text.encode("utf-8")) > MAX_MESSAGE_BYTES:
            raise FrameError(1009)
        return FRAME.validate_json(text)
    except (UnicodeError, ValidationError):
        raise FrameError() from None


def _encode(frame_type: str, **fields: object) -> str:
    return json.dumps(
        {"v": VERSION, "type": frame_type, **fields}, separators=(",", ":")
    )


def welcome(match_id: str, code: str, seat: Seat, token: str, ack: int) -> str:
    return _encode(
        "welcome", match_id=match_id, code=code, seat=seat, token=token, ack=ack
    )


def error(reason: ErrorReason) -> str:
    return _encode("error", reason=reason)


@dataclass(frozen=True)
class SeatStatus:
    connected: bool
    ack: int


@dataclass(frozen=True)
class MatchOutcome:
    winner: Seat | None
    reason: Literal[
        "collision", "limit", "goals", "forfeit", "abandoned", "sync_timeout"
    ]


def _player(player: Player, status: SeatStatus) -> dict[str, object]:
    x, y = player.position
    return {
        "x": x,
        "y": y,
        "dir": player.direction,
        "connected": status.connected,
        "crashed": player.crashed,
        "ack": status.ack,
    }


def _paddle(player: hockey.Paddle, status: SeatStatus) -> dict[str, object]:
    return {
        "x": round(player.x, 2),
        "y": round(player.y, 2),
        "score": player.score,
        "connected": status.connected,
        "ack": status.ack,
    }


def snapshot(
    match_id: str,
    rev: int,
    phase: Phase,
    remaining_ms: int | None,
    board: GameState | hockey.Rink,
    seats: Mapping[Seat, SeatStatus],
    outcome: MatchOutcome | None,
    *,
    previous_match_id: str | None = None,
    rematch_ready: tuple[Seat, ...] = (),
    ready_rev: int | None = None,
    delay_ms: Mapping[Seat, int] | None = None,
) -> str:
    claimed_b = "B" in seats
    round_fields: dict[str, object] = {}
    if isinstance(board, hockey.Rink):
        if ready_rev is not None:
            round_fields["ready_rev"] = ready_rev
        if delay_ms:
            round_fields["delay_ms"] = delay_ms
        players = {
            "A": _paddle(board.a, seats["A"]),
            "B": _paddle(board.b, seats["B"]) if claimed_b else None,
        }
        round_fields.update(
            game="hockey",
            puck={"x": round(board.puck.x, 2), "y": round(board.puck.y, 2)},
            serve_ticks=board.serve_ticks,
        )
    else:
        players = {
            "A": _player(board.a, seats["A"]),
            "B": _player(board.b, seats["B"]) if claimed_b else None,
        }
        cells = board.occupied if claimed_b else board.occupied - {board.b.position}
        round_fields["occupied"] = sorted(y * WIDTH + x for x, y in cells)
    if previous_match_id is not None:
        round_fields["previous_match_id"] = previous_match_id
    if rematch_ready:
        round_fields["rematch_ready"] = rematch_ready
    return _encode(
        "snapshot",
        match_id=match_id,
        rev=rev,
        phase=phase,
        tick=board.tick,
        remaining_ms=remaining_ms,
        players=players,
        outcome=None
        if outcome is None
        else {"winner": outcome.winner, "reason": outcome.reason},
        **round_fields,
    )
