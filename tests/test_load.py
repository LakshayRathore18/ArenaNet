from copy import deepcopy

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
