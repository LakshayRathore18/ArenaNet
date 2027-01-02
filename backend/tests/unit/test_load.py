import asyncio
import json
from copy import deepcopy
from time import perf_counter

import pytest

from tools import load
from tools.load import Agreement, SeatProbes, percentile


def test_comparator_flags_divergence_duplicates_and_missing_overlap():
    state = {"match_id": "match", "rev": 3, "phase": "RUNNING", "occupied": [2]}
    agreement = Agreement("match")
    agreement.observe("A", state)
    agreement.observe("A", state)
    agreement.observe("B", state | {"occupied": [1]})
    agreement.observe("B", state | {"rev": 5})
    assert agreement.counts == {
        "ordering_failures": 1,
        "shared_revisions": 1,
        "divergent_revisions": 1,
        "revision_gaps": 1,
    }
    terminal = {
        "tick": 1,
        "occupied": [2],
        "players": {"A": {"ack": 1, "connected": True}},
        "outcome": {"winner": "A", "reason": "collision"},
    }
    other = deepcopy(terminal)
    other["players"]["A"]["connected"] = False
    agreement.complete(terminal, other)
    assert agreement.counts["missing_shared_running"] == 1
    assert agreement.counts["terminal_mismatches"] == 0
    agreement.complete(
        terminal, other | {"outcome": {"winner": "B", "reason": "collision"}}
    )
    assert agreement.counts["terminal_mismatches"] == 1


def test_probe_uses_first_exact_ack_and_reports_missing_transmissions():
    state = SeatProbes()
    missed = state.add(1.0)
    missed.sent = 1.0
    exact = state.add(1.4)
    exact.sent = 1.4
    unsent = state.add(1.8)
    state.observe(2, 1.5)
    state.observe(2, 1.6)
    assert missed.result(2.0) == "superseded"
    assert exact.received == 1.5 and exact.result(2.0) == "exact"
    assert unsent.result(2.0) == "unsent"
    assert percentile([], 0.95) is None
    assert percentile([3.0, 1.0, 2.0], 0.95) == 3.0


def hockey_frame(rev=1, phase="RUNNING", match="current", **extra):
    return dict(
        type="snapshot",
        game="hockey",
        phase=phase,
        match_id=match,
        rev=rev,
        tick=8,
        serve_ticks=0,
        puck={"x": 50, "y": 40},
        players={
            seat: {"ack": 0, "score": 1, "x": 45, "y": 23, "connected": True}
            for seat in "AB"
        },
        outcome={"reason": "goals", "winner": "A"} if phase == "FINISHED" else None,
        **extra,
    )


def test_hockey_comparison_catches_score_and_terminal_even_at_different_revs():
    agreement = Agreement("current")
    frame = hockey_frame()
    agreement.observe("A", frame)
    agreement.observe("A", frame)
    other = deepcopy(frame)
    other["players"]["A"]["score"] += 1
    agreement.observe("B", other)
    assert (
        agreement.counts["divergent_revisions"]
        == agreement.counts["ordering_failures"]
        == 1
    )
    agreement.complete(frame, other | {"rev": 2})
    assert (
        agreement.counts["terminal_mismatches"]
        == agreement.counts["missing_shared_running"]
        == 1
    )
    for rev in range(2, 250):
        for seat in "AB":
            agreement.observe(seat, hockey_frame(rev))
    assert len(agreement.views["A"]) <= 128
    assert agreement.counts["shared_running"] == 248


def test_hockey_ack_is_match_scoped_and_classifies_unfinished():
    trial = load.Trial(0, 10)
    targets = load.Targets("current", trial)
    targets.pending = {i: load.Probe(i, sent=i) for i in range(1, 6)}
    targets.observe("old", 3, 3.1)
    assert len(targets.pending) == 5
    targets.observe("current", 2, 2.02)
    targets.observe("current", 2, 2.03)
    targets.observe("current", 3, 4.2)
    targets.finish(5.2)
    assert trial.counts == {
        "superseded": 1,
        "exact": 1,
        "late_ack": 1,
        "timed_out": 1,
        "missing_at_end": 1,
    }
    assert trial.acks_ms == [20, 1200]


class Frames:
    def __init__(self, *frames):
        self.frames = iter(frames)
        self.sent = []

    async def recv(self):
        frame = next(self.frames)
        if isinstance(frame, Exception):
            raise frame
        return json.dumps(frame)

    async def send(self, data):
        self.sent.append(json.loads(data))


@pytest.mark.asyncio
async def test_ready_once_per_revision_and_missing_reply():
    frames = Frames(
        hockey_frame(1, "SYNCING", ready_rev=1),
        hockey_frame(2, "SYNCING", ready_rev=1),
        hockey_frame(3, "SYNCING", ready_rev=3),
        hockey_frame(4, "FINISHED") | {"outcome": {"reason": "sync_timeout"}},
    )
    with pytest.raises(load.AdmissionError):
        await load.hockey_seat(frames, "A", Agreement("current"), load.Trial(0, 1), 0)
    assert [msg["rev"] for msg in frames.sent] == [1, 3]


@pytest.mark.asyncio
async def test_rematch_checks_predecessor_and_skips_old_votes():
    new = hockey_frame(1, "SYNCING", "next", previous_match_id="current")
    frames = Frames(
        hockey_frame(2, "FINISHED"), new, new | {"previous_match_id": "other"}
    )
    old = Agreement("current")
    assert await load.next_match(frames, "A", old) == new
    with pytest.raises(load.AdmissionError):
        await load.next_match(frames, "A", old)


@pytest.mark.asyncio
async def test_disconnect_during_drain_retires_both_readers():
    now = perf_counter()
    trial = load.Trial(now - 1, now)
    sockets = {
        "A": Frames(hockey_frame(), OSError()),
        "B": Frames(hockey_frame(), hockey_frame(2, "FINISHED")),
    }
    before = asyncio.all_tasks()
    with pytest.raises(OSError):
        await load.rounds(sockets, "current", trial, 42)
    assert asyncio.all_tasks() == before
    assert not trial.counts["pairs_checked"]
