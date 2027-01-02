"""Process-local counters with bounded dimensions."""

import json
import logging
from bisect import bisect_left
from datetime import UTC, datetime

from app.protocol import Phase

BUCKETS_MS = (0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500)
PHASES = ("WAITING", "SYNCING", "COUNTDOWN", "RUNNING", "PAUSED", "FINISHED")
logger = logging.getLogger("uvicorn.error").getChild("arenanet")


class Histogram:
    def __init__(self) -> None:
        self.counts = [0] * (len(BUCKETS_MS) + 1)

    def observe(self, seconds: float) -> None:
        self.counts[bisect_left(BUCKETS_MS, seconds * 1000)] += 1

    def cumulative(self) -> dict[str, int]:
        total = 0
        result = {}
        for label, count in zip(
            (*map(str, BUCKETS_MS), "overflow"), self.counts, strict=True
        ):
            total += count
            result[label] = total
        return result


class Metrics:
    def __init__(self) -> None:
        self.admissions = dict.fromkeys(
            (
                "accepted",
                "origin",
                "invalid",
                "unavailable",
                "full",
                "busy",
                "timeout",
                "closed",
            ),
            0,
        )
        self.disconnects = dict.fromkeys(
            (
                "normal",
                "transport",
                "shutdown",
                "replaced",
                "invalid",
                "rate_limited",
                "overload",
                "send_timeout",
                "cancelled",
            ),
            0,
        )
        self.totals = dict.fromkeys(
            (
                "turns_received",
                "turns_consumed",
                "targets_replaced",
                "turns_rejected",
                "snapshots_sent",
                "snapshots_replaced",
                "messages_sent",
                "payload_bytes_sent",
                "resumes",
                "completions",
                "send_timeouts",
                "admission_timeouts",
                "overruns",
            ),
            0,
        )
        self.command_queue_peak = 0
        self.tick_lateness_ms = Histogram()
        self.input_dispatch_ms = Histogram()
        self.pending_ms = Histogram()
        self.send_ms = Histogram()
        self.step_ms = Histogram()
        self.serialization_ms = Histogram()

    def report(self, open_sockets: int, phases: list[Phase]) -> dict[str, object]:
        return {
            "open_sockets": open_sockets,
            "rooms_by_phase": {phase: phases.count(phase) for phase in PHASES},
            "admissions": self.admissions.copy(),
            "disconnects": self.disconnects.copy(),
            **self.totals,
            "command_queue_peak": self.command_queue_peak,
            "tick_lateness_ms": self.tick_lateness_ms.cumulative(),
            "input_dispatch_ms": self.input_dispatch_ms.cumulative(),
            "pending_ms": self.pending_ms.cumulative(),
            "send_ms": self.send_ms.cumulative(),
            "step_ms": self.step_ms.cumulative(),
            "serialization_ms": self.serialization_ms.cumulative(),
        }


def lifecycle(
    event: str, match_id: str, phase: Phase, tick: int, reason: str | None
) -> None:
    if logger.isEnabledFor(logging.INFO):
        logger.info(
            "%s",
            json.dumps(
                {
                    "timestamp": datetime.now(UTC).isoformat(),
                    "event": event,
                    "match_id": match_id,
                    "phase": phase,
                    "tick": tick,
                    "reason": reason,
                },
                separators=(",", ":"),
            ),
        )
