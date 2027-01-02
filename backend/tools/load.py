"""One process driving independent pairs through ArenaNet's public WebSocket."""

import argparse
import asyncio
import json
import random
from collections import Counter
from dataclasses import dataclass, field
from math import ceil, isfinite, sin, tau
from pathlib import Path
from time import perf_counter as monotonic  # Sub-millisecond resolution on Windows 3.12
from urllib.parse import urlsplit
from urllib.request import urlopen

from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import WebSocketException

PROBE_INTERVAL_SECONDS = 0.4
FIRST_PROBE_SECONDS = 0.2
SEND_LAG_LIMIT_SECONDS = 0.1
ACK_LIMIT_SECONDS = 1.0
ROOM_TIMEOUT_SECONDS = 40
DRAIN_SECONDS = ROOM_TIMEOUT_SECONDS + 5


def percentile(samples: list[float], fraction: float) -> float | None:
    return sorted(samples)[ceil(len(samples) * fraction) - 1] if samples else None


def terminal_board(snapshot: dict) -> tuple:
    players = {
        seat: {key: value for key, value in player.items() if key != "connected"}
        for seat, player in snapshot["players"].items()
    }
    if snapshot.get("game") == "hockey":
        return (
            snapshot["tick"],
            snapshot["puck"],
            snapshot["serve_ticks"],
            players,
            snapshot["outcome"],
        )
    return snapshot["tick"], snapshot["occupied"], players, snapshot["outcome"]


@dataclass
class Agreement:
    match_id: str
    views: dict[str, dict[int, dict]] = field(
        default_factory=lambda: {"A": {}, "B": {}}
    )
    counts: Counter = field(default_factory=Counter)

    def observe(self, seat: str, snapshot: dict) -> None:
        seen = self.views[seat]
        rev = snapshot["rev"]
        previous = next(reversed(seen), None)
        if snapshot["match_id"] != self.match_id:
            self.counts["foreign_matches"] += 1
            return
        if previous is not None:
            if rev <= previous:
                self.counts["ordering_failures"] += 1
                return
            self.counts["revision_gaps"] += rev - previous - 1
        peer = self.views["B" if seat == "A" else "A"]
        other = peer.get(rev)
        if other is not None:
            self.counts["shared_revisions"] += 1
            if snapshot != other:
                self.counts["divergent_revisions"] += 1
            elif snapshot["phase"] == "RUNNING":
                self.counts["shared_running"] += 1
        seen[rev] = snapshot
        # Keep only a bounded history, even for a round with no goals.
        if len(seen) > 128:
            oldest = next(iter(seen))
            if oldest > next(reversed(peer), 0):
                self.counts["comparison_overflow"] += 1
            del seen[oldest]

    def complete(self, a: dict, b: dict) -> None:
        if not self.counts["shared_running"]:
            self.counts["missing_shared_running"] += 1
        if terminal_board(a) != terminal_board(b):
            self.counts["terminal_mismatches"] += 1


@dataclass
class Probe:
    scheduled: float
    wake: float | None = None
    sent: float | None = None
    received: float | None = None
    superseded: bool = False

    def result(self, finished: float) -> str:
        if self.sent is None:
            return "unsent"
        if self.received is not None:
            return (
                "exact"
                if self.received - self.sent <= ACK_LIMIT_SECONDS
                else "late_ack"
            )
        if self.superseded:
            return "superseded"
        return (
            "timed_out"
            if finished - self.sent >= ACK_LIMIT_SECONDS
            else "missing_at_end"
        )


@dataclass
class SeatProbes:
    probes: dict[int, Probe] = field(default_factory=dict)
    next_deadline: float | None = None
    acknowledged: int = 0

    def add(self, scheduled: float) -> Probe:
        entry = Probe(scheduled)
        self.probes[len(self.probes) + 1] = entry
        return entry

    def observe(self, ack: int, now: float) -> None:
        for seq in range(self.acknowledged + 1, min(ack, len(self.probes)) + 1):
            probe = self.probes.get(seq)
            if probe is not None and probe.sent is not None:
                if seq == ack:
                    probe.received = now
                else:
                    probe.superseded = True
        self.acknowledged = max(self.acknowledged, ack)

    def end_window(self, now: float) -> None:
        while self.next_deadline is not None and self.next_deadline <= now:
            self.add(self.next_deadline)
            self.next_deadline += PROBE_INTERVAL_SECONDS
        self.next_deadline = None


async def send(socket: ClientConnection, kind: str, **fields: object) -> None:
    await socket.send(
        json.dumps({"v": 1, "type": kind, **fields}, separators=(",", ":"))
    )


async def receive(socket: ClientConnection) -> dict:
    return json.loads(await socket.recv())


class AdmissionError(Exception):
    pass


async def admit(
    socket: ClientConnection, seat: str, code: str | None = None, **options: str
) -> dict:
    if code is None:
        await send(socket, "create", **options)
    else:
        await send(socket, "join", code=code, **options)
    frame = await receive(socket)
    if frame.get("type") != "welcome" or frame.get("seat") != seat:
        raise AdmissionError
    return frame


async def send_probes(
    socket: ClientConnection, seat: str, state: SeatProbes, direction: str
) -> None:
    while (due := state.next_deadline) is not None:
        await asyncio.sleep(max(0, due - monotonic()))
        probe = state.add(due)
        probe.wake = now = monotonic()
        state.next_deadline = due + PROBE_INTERVAL_SECONDS
        if now - due > SEND_LAG_LIMIT_SECONDS:
            continue
        seq = len(state.probes)
        candidate = ("N" if seat == "A" else "S") if seq == 4 else direction
        probe.sent = now
        try:
            await send(socket, "turn", seq=seq, dir=candidate)
        except (WebSocketException, asyncio.CancelledError):
            if probe.received is None:
                probe.sent = None
            raise
        direction = candidate


async def play_seat(
    socket: ClientConnection, seat: str, agreement: Agreement, state: SeatProbes
) -> dict:
    sender = None
    try:
        while True:
            frame = await receive(socket)
            now = monotonic()
            if frame.get("type") != "snapshot":
                raise AdmissionError
            agreement.observe(seat, frame)
            if frame["match_id"] != agreement.match_id:
                continue
            player = frame["players"].get(seat)
            if player is not None:
                state.observe(player["ack"], now)
            if frame["phase"] == "FINISHED":
                return frame
            if frame["phase"] == "RUNNING" and sender is None:
                state.next_deadline = now + FIRST_PROBE_SECONDS
                sender = asyncio.create_task(
                    send_probes(socket, seat, state, player["dir"])
                )
            elif frame["phase"] == "PAUSED" and sender is not None:
                sender.cancel()
                await asyncio.gather(sender, return_exceptions=True)
                sender = None
                state.end_window(now)
    finally:
        finished = monotonic()
        if sender is not None:
            sender.cancel()
            await asyncio.gather(sender, return_exceptions=True)
        state.end_window(finished)


@dataclass
class Trial:
    start: float
    end: float
    counts: Counter = field(default_factory=Counter)
    agreements: Counter = field(default_factory=Counter)
    outcomes: Counter = field(default_factory=Counter)
    acks_ms: list[float] = field(default_factory=list)
    probe_lag_ms: list[float] = field(default_factory=list)
    active_pairs: int = 0
    phase_seconds: Counter = field(default_factory=Counter)

    def record(self, state: SeatProbes, finished: float) -> None:
        for probe in state.probes.values():
            self.record_probe(probe, finished)

    def record_probe(self, probe: Probe, finished: float) -> None:
        if self.start <= probe.scheduled < self.end:
            self.counts[probe.result(finished)] += 1
            if probe.wake is not None:
                self.probe_lag_ms.append(
                    round((probe.wake - probe.scheduled) * 1000, 4)
                )
            if probe.sent is not None and probe.received is not None:
                self.acks_ms.append(round((probe.received - probe.sent) * 1000, 4))


async def run_pair(url: str, origin: str, delay: float, trial: Trial) -> None:
    await asyncio.sleep(delay)
    while monotonic() < trial.end:
        states = {seat: SeatProbes() for seat in ("A", "B")}
        agreement = None
        connected = False
        try:
            async with (
                asyncio.timeout(ROOM_TIMEOUT_SECONDS),
                connect(
                    url, origin=origin, proxy=None, open_timeout=5, close_timeout=2
                ) as a,
            ):
                host = await admit(a, "A")
                async with connect(
                    url, origin=origin, proxy=None, open_timeout=5, close_timeout=2
                ) as b:
                    guest = await admit(b, "B", host["code"])
                    if guest["match_id"] != host["match_id"]:
                        trial.agreements["foreign_matches"] += 1
                        return
                    agreement = Agreement(host["match_id"])
                    connected = True
                    trial.active_pairs += 1
                    tasks = [
                        asyncio.create_task(
                            play_seat(sock, seat, agreement, states[seat])
                        )
                        for sock, seat in ((a, "A"), (b, "B"))
                    ]
                    try:
                        a_final, b_final = await asyncio.gather(*tasks)
                    finally:
                        for task in tasks:
                            task.cancel()
                        await asyncio.gather(*tasks, return_exceptions=True)
                    agreement.complete(a_final, b_final)
                    trial.counts["pairs_checked"] += 1
                    if trial.start <= monotonic() < trial.end:
                        outcome = a_final["outcome"]
                        trial.outcomes[
                            f"{outcome['reason']}:{outcome['winner'] or 'draw'}"
                        ] += 1
        except (AdmissionError, TimeoutError, OSError, WebSocketException) as exc:
            trial.counts[f"failures_{type(exc).__name__}"] += 1
            await asyncio.sleep(0.25)
        finally:
            if connected:
                trial.active_pairs -= 1
            if agreement is not None:
                trial.agreements.update(agreement.counts)
            for state in states.values():
                trial.record(state, monotonic())


TARGET_SECONDS = 0.05
HOCKEY_DRAIN_SECONDS = 30
STARTUP_SECONDS = 20
INACTIVITY_SECONDS = 12


@dataclass
class Targets:
    match_id: str
    trial: Trial
    pending: dict[int, Probe] = field(default_factory=dict)
    seq: int = 0
    due: float | None = None

    def observe(self, match_id: str, ack: int, now: float) -> None:
        if match_id != self.match_id:
            return
        while self.pending:
            seq = next(iter(self.pending))
            probe = self.pending[seq]
            if seq == ack:
                probe.received = now
            elif seq < ack:
                probe.superseded = True
            elif now - probe.sent < INACTIVITY_SECONDS:
                break
            self.trial.record_probe(self.pending.pop(seq), now)

    def finish(self, now: float) -> None:
        for entry in self.pending.values():
            self.trial.record_probe(entry, now)
        while self.due is not None and self.due < min(now, self.trial.end):
            self.trial.record_probe(Probe(self.due), now)
            self.due += TARGET_SECONDS

    async def steer(self, socket: ClientConnection, seat: str, offset: float) -> None:
        while self.due is not None and self.due < self.trial.end:
            while (remaining := self.due - monotonic()) > 0:
                await asyncio.sleep(remaining)
            now = monotonic()
            while self.due + TARGET_SECONDS <= now and self.due < self.trial.end:
                self.trial.record_probe(Probe(self.due), now)
                self.due += TARGET_SECONDS
            if self.due >= self.trial.end or now >= self.trial.end:
                return
            self.seq += 1
            self.pending[self.seq] = Probe(self.due, wake=now, sent=now)
            self.due += TARGET_SECONDS
            await send(
                socket,
                "paddle",
                match_id=self.match_id,
                seq=self.seq,
                x=round(240 + 160 * sin(0.19 * self.seq + offset)),
                y=620 if seat == "A" else 100,
            )


async def hockey_seat(
    socket: ClientConnection,
    seat: str,
    agreement: Agreement,
    trial: Trial,
    offset: float,
    first: dict | None = None,
) -> dict:
    targets = Targets(agreement.match_id, trial)
    ready = None
    sender = None
    phase = None
    since = monotonic()
    try:
        while True:
            frame = (
                first
                if first is not None
                else await asyncio.wait_for(receive(socket), INACTIVITY_SECONDS)
            )
            first = None
            now = monotonic()
            if frame.get("type") != "snapshot" or frame.get("game") != "hockey":
                raise AdmissionError
            agreement.observe(seat, frame)
            if frame["match_id"] != agreement.match_id:
                raise AdmissionError
            targets.observe(frame["match_id"], frame["players"][seat]["ack"], now)
            if phase != frame["phase"]:
                if seat == "A" and phase:
                    trial.phase_seconds[phase] += max(
                        0, min(now, trial.end) - max(since, trial.start)
                    )
                phase, since = frame["phase"], now
            if phase == "FINISHED":
                if frame["outcome"]["reason"] != "goals":
                    raise AdmissionError
                return frame
            if phase == "PAUSED":
                raise AdmissionError
            if phase != "RUNNING" and now - since > STARTUP_SECONDS:
                raise TimeoutError
            if "ready_rev" in frame and frame["ready_rev"] != ready:
                ready = frame["ready_rev"]
                await send(socket, "ready", match_id=agreement.match_id, rev=ready)
            if phase == "RUNNING" and sender is None:
                targets.due = now
                sender = asyncio.create_task(targets.steer(socket, seat, offset))
            if sender and sender.done():
                sender.result()
    finally:
        now = monotonic()
        if seat == "A" and phase:
            trial.phase_seconds[phase] += max(
                0, min(now, trial.end) - max(since, trial.start)
            )
        if sender:
            sender.cancel()
            await asyncio.gather(sender, return_exceptions=True)
        targets.finish(now)


async def next_match(socket: ClientConnection, seat: str, old: Agreement) -> dict:
    while True:
        frame = await receive(socket)
        if frame.get("type") != "snapshot":
            raise AdmissionError
        if frame["match_id"] != old.match_id:
            if (
                frame.get("previous_match_id") != old.match_id
                or frame["phase"] != "SYNCING"
            ):
                raise AdmissionError
            return frame
        old.observe(seat, frame)
        if frame["phase"] != "FINISHED":
            raise AdmissionError


async def rounds(
    sockets: dict[str, ClientConnection], match_id: str, trial: Trial, seed: int
) -> None:
    rng = random.Random(seed)
    offsets = {seat: rng.random() * tau for seat in sockets}
    first = {}
    while True:
        agreement = Agreement(match_id)
        tasks = {
            seat: asyncio.create_task(
                hockey_seat(
                    sock, seat, agreement, trial, offsets[seat], first.get(seat)
                )
            )
            for seat, sock in sockets.items()
        }
        try:
            a, b = await asyncio.gather(*tasks.values())
            agreement.complete(a, b)
            trial.counts["pairs_checked"] += 1
            now = monotonic()
            if trial.start <= now < trial.end:
                trial.outcomes["goals:" + a["outcome"]["winner"]] += 1
            if now >= trial.end:
                return
            async with asyncio.timeout(STARTUP_SECONDS):
                for socket in sockets.values():
                    await send(socket, "rematch", match_id=match_id)
                first = {
                    seat: await next_match(sock, seat, agreement)
                    for seat, sock in sockets.items()
                }
                match_id = first["A"]["match_id"]
                if first["B"]["match_id"] != match_id:
                    agreement.counts["foreign_matches"] += 1
                    raise AdmissionError
            trial.phase_seconds["FINISHED"] += max(
                0, min(monotonic(), trial.end) - max(now, trial.start)
            )
        finally:
            for task in tasks.values():
                task.cancel()
            await asyncio.gather(*tasks.values(), return_exceptions=True)
            trial.agreements.update(agreement.counts)


async def hockey_pair(
    url: str, origin: str, delay: float, trial: Trial, seed: int
) -> None:
    await asyncio.sleep(delay)

    def client():
        return connect(url, origin=origin, proxy=None, open_timeout=5, close_timeout=2)

    try:
        async with client() as a, client() as b:
            async with asyncio.timeout(STARTUP_SECONDS):
                host = await admit(a, "A", game="hockey")
                guest = await admit(b, "B", host["code"], game="hockey")
                if host["match_id"] != guest["match_id"]:
                    trial.agreements["foreign_matches"] += 1
                    raise AdmissionError
            trial.active_pairs += 1
            drain = asyncio.timeout_at(
                asyncio.get_running_loop().time()
                + max(0, trial.end - monotonic())
                + HOCKEY_DRAIN_SECONDS
            )
            try:
                async with drain:
                    await rounds({"A": a, "B": b}, host["match_id"], trial, seed)
            except TimeoutError:
                if not drain.expired():
                    raise
                trial.counts["unfinished"] += 1
            finally:
                trial.active_pairs -= 1
    except (AdmissionError, TimeoutError, OSError, WebSocketException) as exc:
        trial.counts[f"failures_{type(exc).__name__}"] += 1
        trial.counts["unfinished"] += 1


def read_metrics(url: str) -> dict:
    with urlopen(url, timeout=3) as response:
        return json.load(response)


async def sample(url: str, trial: Trial, origin_time: float) -> list[dict]:
    marks = sorted(
        {
            origin_time,
            trial.start,
            trial.end,
            *(
                origin_time + second
                for second in range(1, ceil(trial.end - origin_time))
            ),
        }
    )
    data = []
    for due in marks:
        await asyncio.sleep(max(0, due - monotonic()))
        now = monotonic()
        point = {
            "scheduled_s": round(due - trial.start, 4),
            "actual_s": round(now - trial.start, 4),
            "connected_pairs": trial.active_pairs,
        }
        try:
            point["metrics"] = await asyncio.to_thread(read_metrics, url)
        except (OSError, ValueError):
            trial.counts["metrics_errors"] += 1
        data.append(point)
    return data


def positive(value: str) -> float:
    result = float(value)
    if not isfinite(result) or result <= 0:
        raise argparse.ArgumentTypeError("expected a positive finite duration")
    return result


async def run(args: argparse.Namespace, origin: str) -> dict:
    origin_time = monotonic()
    start = origin_time + args.warmup
    trial = Trial(start, start + args.duration)
    rng = random.Random(args.seed)
    ramp = min(5.0, args.warmup)
    pairs = []
    for index in range(args.pairs):
        delay = ramp * (index + rng.random()) / args.pairs
        if args.game == "hockey":
            pair = hockey_pair(args.url, origin, delay, trial, args.seed * 1000 + index)
        else:
            pair = run_pair(args.url, origin, delay, trial)
        pairs.append(asyncio.create_task(pair))
    try:
        samples = await sample(origin + "/metrics", trial, origin_time)
        await asyncio.wait_for(asyncio.gather(*pairs), DRAIN_SECONDS)
    finally:
        for pair in pairs:
            pair.cancel()
        await asyncio.gather(*pairs, return_exceptions=True)
    return {
        "game": args.game,
        "phase_seconds": dict(trial.phase_seconds),
        "pairs": args.pairs,
        "warmup_s": args.warmup,
        "duration_s": args.duration,
        "seed": args.seed,
        "counts": dict(trial.counts),
        "agreement": dict(trial.agreements),
        "outcomes": dict(trial.outcomes),
        "ack_ms": trial.acks_ms,
        "probe_lag_ms": trial.probe_lag_ms,
        "samples": samples,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="ws://127.0.0.1:8000/ws")
    parser.add_argument("--game", choices=("grid", "hockey"), default="grid")
    parser.add_argument("--pairs", type=int, default=1)
    parser.add_argument("--warmup", type=positive, default=30.0)
    parser.add_argument("--duration", type=positive, default=300.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    address = urlsplit(args.url)
    if (
        address.scheme not in ("ws", "wss")
        or not address.hostname
        or address.username is not None
        or address.query
        or address.fragment
    ):
        parser.error("use a WebSocket URL without credentials, query or fragment")
    if not 1 <= args.pairs <= 100:
        parser.error("--pairs must be between 1 and 100")
    origin = ("https" if address.scheme == "wss" else "http") + "://" + address.netloc
    report = asyncio.run(run(args, origin))
    if args.output:
        args.output.write_text(
            json.dumps(report, separators=(",", ":")) + "\n", encoding="utf-8"
        )
    latency = report["ack_ms"]
    print(
        json.dumps(
            {
                key: report[key]
                for key in ("pairs", "seed", "counts", "agreement", "outcomes")
            }
            | {"ack_p95_ms": percentile(latency, 0.95)}
        )
    )
    failures = {
        "comparison_overflow",
        "foreign_matches",
        "ordering_failures",
        "divergent_revisions",
        "missing_shared_running",
        "terminal_mismatches",
    }
    if args.game == "hockey":
        counts = report["counts"]
        scheduled = sum(
            counts.get(key, 0)
            for key in (
                "exact",
                "late_ack",
                "superseded",
                "timed_out",
                "missing_at_end",
                "unsent",
            )
        )
        if (
            not scheduled
            or counts.get("unsent", 0) > 0.01 * scheduled
            or counts.get("metrics_errors")
        ):
            return 1
    return int(
        bool(failures & report["agreement"].keys())
        or (
            args.game == "hockey"
            and any(k.startswith("failures_") for k in report["counts"])
        )
        or not report["counts"].get("pairs_checked")
    )


if __name__ == "__main__":
    raise SystemExit(main())
