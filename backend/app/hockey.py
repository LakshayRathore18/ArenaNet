"""Deterministic air hockey. Positions are rink units, speeds are units per second."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from math import hypot, sqrt
from typing import Literal

from app.game import Seat

WIDTH = 480
HEIGHT = 720
GOAL_WIDTH = 208
PADDLE_RADIUS = 30
PUCK_RADIUS = 16
# Leave a puck-wide lane at the rails and between opposing paddles.
RAIL_CLEARANCE = PADDLE_RADIUS + 2 * PUCK_RADIUS
CENTER_CLEARANCE = PADDLE_RADIUS + PUCK_RADIUS
PADDLE_SPEED = 1200
MAX_PUCK_SPEED = 900
MIN_PUCK_SPEED = 240
MIN_VERTICAL_SPEED = 100
TICK_SECONDS = 1 / 30
SUBSTEPS = 4
STEP_SECONDS = TICK_SECONDS / SUBSTEPS
OPENING_TICKS = 30
SERVE_TICKS = 21
WIN_SCORE = 5

type Point = tuple[float, float]


@dataclass(frozen=True)
class Paddle:
    x: float
    y: float
    target: Point
    score: int = 0


@dataclass(frozen=True)
class Puck:
    x: float = WIDTH / 2
    y: float = HEIGHT / 2
    vx: float = 22
    vy: float = 240


@dataclass(frozen=True)
class Result:
    winner: Seat
    reason: Literal["goals"] = "goals"


@dataclass(frozen=True)
class Rink:
    a: Paddle = Paddle(240, 620, (240, 620))
    b: Paddle = Paddle(240, 100, (240, 100))
    puck: Puck = Puck()
    tick: int = 0
    serve_ticks: int = 0
    outcome: Result | None = None


def new_rink() -> Rink:
    """Give both paddles one second to move before the first shot."""
    return Rink(serve_ticks=OPENING_TICKS)


def _aim(paddle: Paddle, target: Point, seat: Seat) -> Paddle:
    x, y = target
    x = max(RAIL_CLEARANCE, min(WIDTH - RAIL_CLEARANCE, x))
    if seat == "A":
        y = max(HEIGHT // 2 + CENTER_CLEARANCE, min(HEIGHT - RAIL_CLEARANCE, y))
    else:
        y = max(RAIL_CLEARANCE, min(HEIGHT // 2 - CENTER_CLEARANCE, y))
    return replace(paddle, target=(x, y))


def _move(paddle: Paddle) -> Paddle:
    dx = paddle.target[0] - paddle.x
    dy = paddle.target[1] - paddle.y
    distance = hypot(dx, dy)
    if not distance:
        return paddle
    fraction = min(1.0, PADDLE_SPEED * STEP_SECONDS / distance)
    return replace(paddle, x=paddle.x + dx * fraction, y=paddle.y + dy * fraction)


def _strike(puck: Puck, old: Paddle, paddle: Paddle) -> Puck | None:
    # In the paddle's frame the puck travels along a line toward a fixed circle.
    dx, dy = puck.x - old.x, puck.y - old.y
    pad_vx = (paddle.x - old.x) / STEP_SECONDS
    pad_vy = (paddle.y - old.y) / STEP_SECONDS
    rx, ry = puck.vx - pad_vx, puck.vy - pad_vy
    contact = PADDLE_RADIUS + PUCK_RADIUS
    gap = dx * dx + dy * dy - contact * contact
    hit_time = 0.0
    if gap >= 0:
        # First root of |offset + relative_velocity * time|² = contact².
        closing = -(dx * rx + dy * ry)
        speed_sq = rx * rx + ry * ry
        discriminant = closing * closing - speed_sq * gap
        if closing <= 0 or discriminant <= 0:
            return None
        hit_time = gap / (closing + sqrt(discriminant))
        if hit_time > STEP_SECONDS:
            return None
        dx += rx * hit_time
        dy += ry * hit_time

    distance = hypot(dx, dy)
    nx, ny = (dx / distance, dy / distance) if distance else (0, 1)
    vx, vy = puck.vx, puck.vy
    approach = rx * nx + ry * ny
    if approach < 0:
        vx -= 2 * approach * nx
        vy -= 2 * approach * ny
        if hypot(vx, vy) < MIN_PUCK_SPEED:
            vx, vy = nx * MIN_PUCK_SPEED, ny * MIN_PUCK_SPEED
        # A flat hit must eventually reach an end of the rink.
        if abs(vy) < MIN_VERTICAL_SPEED:
            vy = -MIN_VERTICAL_SPEED if paddle.y > HEIGHT / 2 else MIN_VERTICAL_SPEED
        speed = hypot(vx, vy)
        if speed > MAX_PUCK_SPEED:
            vx *= MAX_PUCK_SPEED / speed
            vy *= MAX_PUCK_SPEED / speed
    remaining = STEP_SECONDS - hit_time
    dx = nx * contact + (vx - pad_vx) * remaining
    dy = ny * contact + (vy - pad_vy) * remaining
    # A paddle can still overtake the speed-limited puck after reflection.
    distance = hypot(dx, dy)
    if distance < contact:
        dx *= contact / distance
        dy *= contact / distance
    return Puck(paddle.x + dx, paddle.y + dy, vx, vy)


def _goal(state: Rink, scorer: Seat) -> Rink:
    player = state.a if scorer == "A" else state.b
    player = replace(player, score=player.score + 1)
    state = replace(state, a=player) if scorer == "A" else replace(state, b=player)
    if player.score == WIN_SCORE:
        return replace(state, outcome=Result(scorer))
    # Alternate receiving ends and vary the angle across serves.
    goals = state.a.score + state.b.score
    puck = Puck(vx=82 if goals % 4 < 2 else -82, vy=420 if goals % 2 == 0 else -420)
    return replace(state, puck=puck, serve_ticks=SERVE_TICKS)


def step(state: Rink, targets: Mapping[Seat, Point]) -> Rink:
    if state.outcome:
        return state
    a, b, puck = state.a, state.b, state.puck
    if "A" in targets:
        a = _aim(a, targets["A"], "A")
    if "B" in targets:
        b = _aim(b, targets["B"], "B")

    tick = state.tick + 1
    for _ in range(SUBSTEPS):
        old_a, old_b = a, b
        a, b = _move(a), _move(b)
        if state.serve_ticks:
            continue
        # A puck crossing midfield must reach the paddle in its own half first.
        first, second = (old_a, a), (old_b, b)
        if puck.y < HEIGHT / 2:
            first, second = second, first
        hit = _strike(puck, *first)
        other = second[1]
        if hit is None:
            hit = _strike(puck, *second)
            other = first[1]
        if hit:
            puck = hit
            # Both paddles can pinch the rebound. The centre line is always clear.
            if hypot(puck.x - other.x, puck.y - other.y) < CENTER_CLEARANCE:
                puck = replace(puck, y=HEIGHT / 2)
        else:
            puck = replace(
                puck,
                x=puck.x + puck.vx * STEP_SECONDS,
                y=puck.y + puck.vy * STEP_SECONDS,
            )
        x, y, vx, vy = puck.x, puck.y, puck.vx, puck.vy
        if x < PUCK_RADIUS:
            x, vx = PUCK_RADIUS, abs(vx)
        elif x > WIDTH - PUCK_RADIUS:
            x, vx = WIDTH - PUCK_RADIUS, -abs(vx)
        if y < PUCK_RADIUS or y > HEIGHT - PUCK_RADIUS:
            if abs(x - WIDTH / 2) <= GOAL_WIDTH / 2 - PUCK_RADIUS:
                scorer = "A" if y < PUCK_RADIUS else "B"
                return _goal(Rink(a, b, puck, tick), scorer)
            if y < PUCK_RADIUS:
                y, vy = PUCK_RADIUS, abs(vy)
            else:
                y, vy = HEIGHT - PUCK_RADIUS, -abs(vy)
        puck = Puck(x, y, vx, vy)
    return Rink(a, b, puck, tick, max(0, state.serve_ticks - 1))
