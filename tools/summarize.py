"""Summarize benchmark JSON into per-trial Markdown tables."""

import argparse
import json
from math import ceil
from pathlib import Path
from statistics import mean

from tools.load import percentile

MIB = 1024 * 1024
CORRECTNESS_KEYS = (
    "foreign_matches",
    "ordering_failures",
    "divergent_revisions",
    "missing_shared_running",
    "terminal_mismatches",
)
MISSING_ACK_KEYS = ("late_ack", "superseded", "timed_out", "missing_at_end")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def histogram_quantile(before: dict, end: dict, fraction: float) -> str:
    total = end["overflow"] - before["overflow"]
    if total == 0:
        return "—"
    threshold = ceil(total * fraction)
    for bucket, count in end.items():
        if count - before[bucket] >= threshold:
            return ">500" if bucket == "overflow" else f"≤{bucket}"
    raise ValueError("incomplete histogram")


def quantiles(samples: list[float]) -> str:
    return (
        "/".join(f"{percentile(samples, p):.2f}" for p in (0.5, 0.95, 0.99))
        if samples
        else "—"
    )


def histogram_range(first: dict, last: dict, key: str) -> str:
    return "/".join(
        histogram_quantile(first[key], last[key], fraction)
        for fraction in (0.5, 0.95, 0.99)
    )


def resource_columns(
    resources: dict, key: str, warmup: float, duration: float
) -> tuple[str, str]:
    points = [
        point
        for point in resources["samples"]
        if warmup <= point["elapsed_s"] <= warmup + duration
    ]
    if len(points) < 2:
        return "—", "—"
    low, high = points[0], points[-1]
    cpu = (
        (high[key]["cpu_s"] - low[key]["cpu_s"])
        / (high["elapsed_s"] - low["elapsed_s"])
        * 100
    )
    peak = max(point[key]["rss_bytes"] for point in points) / MIB
    return f"{cpu:.2f}%", f"{peak:.1f}"


def table(columns: tuple[str, ...], rows: list[tuple]) -> None:
    for row in (columns, tuple("---" for _ in columns), *rows):
        print("| " + " | ".join(map(str, row)) + " |")
    print()


def summarize(folder: Path) -> None:
    env = load(folder / "environment.json")
    latency_rows, load_rows, resource_rows, rate_rows, correctness_rows = (
        [],
        [],
        [],
        [],
        [],
    )
    for tier in env["tiers"]:
        for seed in env["seeds"]:
            stem = f"pairs-{tier}-seed-{seed}"
            run = load(folder / f"{stem}.json")
            resources = load(folder / f"{stem}.resources.json")
            trial = f"{tier}/{seed}"
            duration = run["duration_s"]
            points = [
                point
                for point in run["samples"]
                if 0 <= point["scheduled_s"] <= duration
            ]
            first, last = (point["metrics"] for point in (points[0], points[-1]))
            seconds = points[-1]["actual_s"] - points[0]["actual_s"]
            counts, agreement = run["counts"], run["agreement"]
            exact = counts.get("exact", 0)
            unsent = counts.get("unsent", 0)
            missing = sum(counts.get(key, 0) for key in MISSING_ACK_KEYS)
            scheduled = exact + unsent + missing
            rate = f"{100 * exact / scheduled:.2f}%" if scheduled else "—"
            steps = (
                last["tick_lateness_ms"]["overflow"]
                - first["tick_lateness_ms"]["overflow"]
            )
            latency_rows.append(
                (
                    trial,
                    steps,
                    histogram_range(first, last, "tick_lateness_ms"),
                    histogram_range(first, last, "step_ms"),
                    histogram_range(first, last, "serialization_ms"),
                    quantiles(run["ack_ms"]),
                    scheduled,
                    exact,
                    unsent,
                    "/".join(str(counts.get(key, 0)) for key in MISSING_ACK_KEYS),
                    rate,
                )
            )

            phase_samples = [
                point["metrics"]["rooms_by_phase"]
                for point in points
                if "metrics" in point
            ]
            mean_rooms = {
                key: mean(phase[key] for phase in phase_samples)
                for key in phase_samples[0]
            }

            connections = [point["connected_pairs"] for point in points]
            full = connections.count(tier) / len(connections) * 100
            load_rows.append(
                (
                    trial,
                    f"{min(connections)}/{mean(connections):.2f}/{max(connections)}",
                    f"{full:.1f}%",
                    f"{mean_rooms['COUNTDOWN']:.2f}",
                    f"{mean_rooms['RUNNING']:.2f}",
                    f"{mean_rooms['PAUSED']:.2f}",
                    f"{mean_rooms['FINISHED']:.2f}/{max(phase['FINISHED'] for phase in phase_samples)}",
                    max(sum(phase.values()) for phase in phase_samples),
                )
            )

            keys = (
                "turns_received",
                "turns_consumed",
                "messages_sent",
                "payload_bytes_sent",
                "completions",
            )
            rate_rows.append(
                (
                    trial,
                    f"{seconds:.3f}",
                    *(f"{(last[key] - first[key]) / seconds:.2f}" for key in keys),
                    last["overruns"] - first["overruns"],
                    last["snapshots_replaced"] - first["snapshots_replaced"],
                    last["command_queue_peak"],
                )
            )
            warmup = run["warmup_s"]
            resource_rows.append(
                (
                    trial,
                    *resource_columns(resources, "server", warmup, duration),
                    *resource_columns(resources, "driver", warmup, duration),
                    f"{resources['server_idle']['rss_bytes'] / MIB:.1f}",
                    f"{resources['server_after']['rss_bytes'] / MIB:.1f}",
                    quantiles(run["probe_lag_ms"]),
                )
            )
            errors = sum(agreement.get(key, 0) for key in CORRECTNESS_KEYS)
            failures = sum(
                count for key, count in counts.items() if key.startswith("failures_")
            )
            admission_failures = (
                sum(last["admissions"].values()) - last["admissions"]["accepted"]
            )
            outcome_counts = (
                ", ".join(
                    f"{name} {count}" for name, count in sorted(run["outcomes"].items())
                )
                or "—"
            )
            correctness_rows.append(
                (
                    trial,
                    counts.get("pairs_checked", 0),
                    agreement.get("shared_running", 0),
                    agreement.get("shared_revisions", 0),
                    agreement.get("revision_gaps", 0),
                    errors,
                    failures,
                    admission_failures,
                    counts.get("metrics_errors", 0),
                    outcome_counts,
                )
            )

    print("### Timing and probes\n")
    table(
        (
            "Pairs/seed",
            "Steps",
            "Lateness ms",
            "Step ms",
            "Serialize ms",
            "Exact ack ms",
            "Scheduled",
            "Exact in 1 s",
            "Unsent",
            "Late ack/superseded/timeout/missing",
            "Exact in 1 s %",
        ),
        latency_rows,
    )
    print("### Concurrency\n")
    table(
        (
            "Pairs/seed",
            "Connected min/mean/max",
            "Full samples",
            "Countdown mean",
            "Running mean",
            "Paused mean",
            "Retained mean/max",
            "Total rooms max",
        ),
        load_rows,
    )
    print("### Throughput and backpressure\n")
    table(
        (
            "Pairs/seed",
            "Window s",
            "Turns/s",
            "Consumed/s",
            "Messages/s",
            "JSON bytes/s",
            "Matches/s",
            "Overruns",
            "Snapshots replaced",
            "Queue peak",
        ),
        rate_rows,
    )
    print("### Resources\n")
    table(
        (
            "Pairs/seed",
            "Server CPU",
            "Server peak MiB",
            "Driver CPU",
            "Driver peak MiB",
            "Server idle MiB",
            "Server after client drain MiB",
            "Probe scheduling lag ms",
        ),
        resource_rows,
    )
    print("### Correctness\n")
    table(
        (
            "Pairs/seed",
            "Complete pairs checked",
            "Shared running",
            "Shared total",
            "Revision gaps",
            "Consistency errors",
            "Client errors",
            "Admission failures",
            "Metrics errors",
            "Window outcomes",
        ),
        correctness_rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    summarize(parser.parse_args().folder)
