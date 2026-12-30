"""Strict inbound frames and JSON encoding for protocol v1."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from app.game import WIDTH, Direction, GameState, Player, Seat

VERSION = 1
MAX_MESSAGE_BYTES = 512
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8
TOKEN_LENGTH = 43  # token_urlsafe(32) without padding
MAX_SEQUENCE = 2_147_483_647

type Phase = Literal["WAITING", "COUNTDOWN", "RUNNING", "PAUSED", "FINISHED"]
type ErrorReason = Literal["invalid", "unavailable", "full", "busy", "rate_limited"]


class ClientFrame(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    v: int = Field(ge=VERSION, le=VERSION)


class Create(ClientFrame):
    type: Literal["create"]


class Join(ClientFrame):
    type: Literal["join"]
    code: str = Field(pattern=rf"^[{CODE_ALPHABET}]{{{CODE_LENGTH}}}$")


class Resume(ClientFrame):
    type: Literal["resume"]
    code: str = Field(pattern=rf"^[{CODE_ALPHABET}]{{{CODE_LENGTH}}}$")
    token: str = Field(pattern=rf"^[A-Za-z0-9_-]{{{TOKEN_LENGTH}}}$")


class Turn(ClientFrame):
    type: Literal["turn"]
    seq: int = Field(ge=1, le=MAX_SEQUENCE)
    dir: Direction


type Request = Create | Join | Resume | Turn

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
    reason: Literal["collision", "limit", "forfeit", "abandoned"]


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


def snapshot(
    match_id: str,
    rev: int,
    phase: Phase,
    remaining_ms: int | None,
    board: GameState,
    seats: Mapping[Seat, SeatStatus],
    outcome: MatchOutcome | None,
) -> str:
    claimed_b = "B" in seats
    cells = board.occupied if claimed_b else board.occupied - {board.b.position}
    return _encode(
        "snapshot",
        match_id=match_id,
        rev=rev,
        phase=phase,
        tick=board.tick,
        remaining_ms=remaining_ms,
        players={
            "A": _player(board.a, seats["A"]),
            "B": _player(board.b, seats["B"]) if claimed_b else None,
        },
        occupied=sorted(y * WIDTH + x for x, y in cells),
        outcome=None
        if outcome is None
        else {"winner": outcome.winner, "reason": outcome.reason},
    )
