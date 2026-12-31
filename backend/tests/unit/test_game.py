from dataclasses import FrozenInstanceError, replace
from random import Random

import pytest

from app.game import GameState, Outcome, Player, in_bounds, new_game, step


def test_starting_board():
    state = new_game()
    assert state.tick == 0
    assert state.outcome is None
    assert state.a == Player((3, 6), "E", False)
    assert state.b == Player((27, 14), "W", False)
    assert state.occupied == {(3, 6), (27, 14)}


def test_games_start_independent_and_immutable():
    first, second = new_game(), new_game()
    assert first is not second
    assert isinstance(first.occupied, frozenset)
    with pytest.raises(FrozenInstanceError):
        first.a.direction = "S"
    assert first == second


@pytest.mark.parametrize("cell", [(0, 0), (30, 20), (30, 0), (0, 20)])
def test_corners_are_playable(cell):
    assert in_bounds(cell)


@pytest.mark.parametrize("cell", [(-1, 0), (31, 0), (0, -1), (0, 21)])
def test_outside_each_edge(cell):
    assert not in_bounds(cell)


@pytest.mark.parametrize(
    "turns, expected_a, expected_b",
    [
        ({}, Player((4, 6), "E"), Player((26, 14), "W")),
        ({"A": "E", "B": "W"}, Player((4, 6), "E"), Player((26, 14), "W")),
        ({"A": "N", "B": "S"}, Player((3, 5), "N"), Player((27, 15), "S")),
        ({"A": "W", "B": "E"}, Player((4, 6), "E"), Player((26, 14), "W")),
    ],
)
def test_first_step(turns, expected_a, expected_b):
    start = new_game()
    moved = step(start, turns)
    assert start == new_game()
    assert moved.tick == 1
    assert moved.outcome is None
    assert (moved.a, moved.b) == (expected_a, expected_b)
    assert moved.occupied == start.occupied | {expected_a.position, expected_b.position}


@pytest.mark.parametrize("turns", [{"A": "NE"}, {"C": "S"}])
def test_unknown_direction_or_seat(turns):
    with pytest.raises(ValueError):
        step(new_game(), turns)


@pytest.mark.parametrize("b_x", [6, 5], ids=["same-target", "swap"])
def test_head_on_draw_leaves_board_unchanged(b_x):
    a = Player((4, 5), "E")
    b = Player((b_x, 5), "W")
    start = GameState(a, b, frozenset({a.position, b.position}))
    end = step(start, {})
    assert end.a == Player(a.position, "E", crashed=True)
    assert end.b == Player(b.position, "W", crashed=True)
    assert end.occupied == start.occupied
    assert end.outcome == Outcome(None, "collision")
    assert step(swap_seats(start), {}) == swap_seats(end)
    assert step(end, {"A": "S"}) is end


def test_entering_a_head_cell_as_it_moves_away():
    a = Player((4, 5), "E")
    b = Player((5, 5), "N")
    start = GameState(a, b, frozenset({a.position, b.position}))
    end = step(start, {})
    assert end.a == Player((4, 5), "E", crashed=True)
    assert end.b == Player((5, 4), "N")
    assert end.outcome == Outcome("B", "collision")
    assert step(swap_seats(start), {}) == swap_seats(end)


def test_own_trail_blocks_a_loop_back_to_start():
    state = new_game()
    for direction in "SWN":
        state = step(state, {"A": direction})
    end = step(state, {"A": "E"})
    assert end.a == Player((2, 6), "E", crashed=True)
    assert end.b == Player((23, 14), "W")
    assert end.outcome == Outcome("B", "collision")
    assert end.occupied == state.occupied | {end.b.position}


def test_opponent_trail_stays_blocked_after_head_moves():
    a = Player((4, 5), "N")
    b = Player((6, 5), "W")
    start = GameState(a, b, frozenset({a.position, b.position}))
    moved = step(start, {})
    end = step(moved, {})
    assert end.a == Player((4, 3), "N")
    assert end.b == Player((5, 5), "W", crashed=True)
    assert end.outcome == Outcome("A", "collision")


def test_one_survivor_at_north_wall():
    state = step(new_game(), {"A": "N"})
    for _ in range(6):
        state = step(state, {})
    assert state.tick == 7
    assert state.a == Player((3, 0), "N", crashed=True)
    assert state.b == Player((20, 14), "W")
    assert state.outcome == Outcome("B", "collision")
    assert len(state.occupied) == 15
    assert (3, -1) not in state.occupied
    assert step(state, {}) is state


def test_no_input_draw_on_tick_28():
    state = new_game()
    for _ in range(27):
        state = step(state, {})
    assert state.outcome is None
    assert state.a.position == (30, 6)
    assert state.b.position == (0, 14)
    end = step(state, {})
    assert end.tick == 28
    assert end.a.crashed and end.b.crashed
    assert end.occupied == state.occupied
    assert end.outcome == Outcome(None, "collision")


def swap_seats(state):
    outcome = state.outcome
    if outcome and outcome.winner:
        outcome = replace(outcome, winner="B" if outcome.winner == "A" else "A")
    return replace(state, a=state.b, b=state.a, outcome=outcome)


@pytest.mark.parametrize("seed", [7, 42, 101])
def test_replay_and_seat_order(seed):
    rng = Random(seed)
    first = new_game()
    replay = new_game()
    swapped = swap_seats(new_game())
    for _ in range(200):
        turns = {"A": rng.choice("NESW"), "B": rng.choice("NESW")}
        first = step(first, turns)
        replay = step(replay, dict(reversed(turns.items())))
        swapped = step(swapped, {"A": turns["B"], "B": turns["A"]})
        assert first == replay == swap_seats(swapped)
        if first.outcome:
            break
    assert first.outcome is not None


@pytest.mark.parametrize("impact", [False, True], ids=["safe", "collision"])
def test_tick_200(impact):
    # Sweep opposite rows, moving to the next row at each wall.
    route = {}
    for tick, horizontal in zip((28, 59, 90, 121, 152, 183), "WEWEWE", strict=True):
        route[tick] = {"A": "N", "B": "S"}
        route[tick + 1] = {"A": horizontal, "B": "E" if horizontal == "W" else "W"}
    if impact:
        route[200] = {"A": "N"}

    state = new_game()
    for tick in range(1, 201):
        assert state.outcome is None
        previous = state
        state = step(previous, route.get(tick, {}))
        assert state.tick == tick
        assert previous.occupied < state.occupied
        assert all(in_bounds(cell) for cell in state.occupied)
        if tick < 200 or not impact:
            assert len(state.occupied) == 2 + 2 * tick
            assert not state.a.crashed and not state.b.crashed

    assert state.b == Player((13, 20), "W")
    if impact:
        assert state.outcome == Outcome("B", "collision")
        assert state.a == Player((16, 0), "N", crashed=True)
        assert len(state.occupied) == 401
    else:
        assert state.outcome == Outcome(None, "limit")
        assert state.a == Player((17, 0), "E")
        assert len(state.occupied) == 402
    assert step(state, {"B": "N"}) is state
