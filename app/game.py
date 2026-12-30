"""Grid Duel rules. One step advances both players by one cell."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

WIDTH = 31
HEIGHT = 21
TICK_LIMIT = 200

type Cell = tuple[int, int]
type Direction = Literal["N", "E", "S", "W"]
type Seat = Literal["A", "B"]

VECTORS: dict[Direction, Cell] = {
    "N": (0, -1),
    "E": (1, 0),
    "S": (0, 1),
    "W": (-1, 0),
}


@dataclass(frozen=True)
class Player:
    position: Cell
    direction: Direction
    crashed: bool = False


@dataclass(frozen=True)
class Outcome:
    winner: Seat | None
    reason: Literal["collision", "limit"]


@dataclass(frozen=True)
class GameState:
    a: Player
    b: Player
    occupied: frozenset[Cell]
    tick: int = 0
    outcome: Outcome | None = None


def new_game() -> GameState:
    a = Player((3, 6), "E")
    b = Player((27, 14), "W")
    return GameState(a, b, frozenset((a.position, b.position)))


def in_bounds(cell: Cell) -> bool:
    x, y = cell
    return 0 <= x < WIDTH and 0 <= y < HEIGHT


def is_reverse(current: Direction, requested: Direction) -> bool:
    dx, dy = VECTORS[current]
    return VECTORS[requested] == (-dx, -dy)


def _propose(player: Player, direction: Direction) -> Player:
    if direction not in VECTORS:
        raise ValueError("Unknown direction")
    if is_reverse(player.direction, direction):
        direction = player.direction
    x, y = player.position
    dx, dy = VECTORS[direction]
    return Player((x + dx, y + dy), direction)


def _resolve(
    current: Player, move: Player, other: Player, occupied: frozenset[Cell]
) -> Player:
    target = move.position
    if target == other.position or target in occupied or not in_bounds(target):
        return Player(current.position, move.direction, crashed=True)
    return move


def step(state: GameState, turns: Mapping[Seat, Direction]) -> GameState:
    """Apply at most one turn per seat. Missing or reversing turns go straight."""
    if state.outcome is not None:
        return state
    if any(seat not in ("A", "B") for seat in turns):
        raise ValueError("Unknown seat")

    # Both moves see the old board, including the other player's current head.
    move_a = _propose(state.a, turns.get("A", state.a.direction))
    move_b = _propose(state.b, turns.get("B", state.b.direction))
    a = _resolve(state.a, move_a, move_b, state.occupied)
    b = _resolve(state.b, move_b, move_a, state.occupied)

    tick = state.tick + 1
    occupied = state.occupied | {a.position, b.position}
    outcome = None
    if a.crashed and b.crashed:
        outcome = Outcome(None, "collision")
    elif a.crashed:
        outcome = Outcome("B", "collision")
    elif b.crashed:
        outcome = Outcome("A", "collision")
    elif tick == TICK_LIMIT:
        outcome = Outcome(None, "limit")

    return GameState(a, b, occupied, tick, outcome)
