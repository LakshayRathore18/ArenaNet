# ArenaNet backend interview plan

**Adopted 2027-01-02 · Implementation base `ee28277`**

[TODO.md](../../TODO.md) remains the only task tracker.

**The question to answer in an interview**

How many simultaneous two-player games can one Python worker handle while keeping input responsive and both players in agreement? What evidence explains the first limit?

Aim to leave an interviewer with three things they can inspect in five minutes — a reproducible hockey benchmark, one engineering decision backed by measurements, and a test that proves one struggling player cannot freeze another room.

| Order | Work | Evidence to show |
| --- | --- | --- |
| P9 | Measure the actual game | A dated report with per-trial latency, load, cost and correctness |
| P10 | Investigate one bottleneck | A controlled comparison and a decision to keep or discard the change |
| P11 | Explain delays | A short trace connecting an input to an authoritative update |
| P12 | Demonstrate recovery | A repeatable failure test with assertions for both rooms |
| P13 | Package the evidence | A passing build, a short README section and a practiced demo |

**If interview preparation time is short**, do P9, one P10 experiment, one P12 failure test and the P13 demo. Use existing metrics first. Skip extra infrastructure and broad refactors.

## P9 · Measure air hockey

The [published baseline](../benchmarks/2026-12-30-loopback.md) covers 10 Hz Grid Duel. Hockey advances at 30 Hz, uses continuous paddle targets and waits for readiness replies. The short exploratory checks from the review are useful for selecting test sizes. Leave them out of résumé claims.

### P9.1 · Define the workload before collecting numbers

1. Add a separate hockey section to the [testing guide](../guides/TESTING.md). Use Python 3.12, one Uvicorn worker, a separate Python driver and loopback. Keep the [existing server settings](../../backend/tools/bench_server.py). Record the date, source revision, dirty files, hardware, OS, dependency versions and transport settings.
2. Use two simulated WebSocket clients per room. Send a changing target every 50 ms per seat during `RUNNING`. For a repeatable path, use `x = round(240 + 160 × sin(0.19 × seq + offset))`, with a seeded offset per seat and fixed y values of 620 for A and 100 for B. This models continuous movement. It does not measure browser drawing or human reactions.
3. Start pairs gradually over five seconds. Reuse each room through rematches. Count time in syncing, countdown, play and other phases separately. A room occupied by two clients can still be waiting for play to start.
4. Set proposed local targets before the first full run. At 10 requested pairs, aim for p95 exact acknowledgement within 75 ms, p95 tick lateness within 20 ms and at least 95% of sent targets acknowledged exactly within one second in each trial. Two 33.3 ms ticks plus a small allowance motivate the latency goal. Flag any trial that loses connected pairs during measurement, skips more than 1% of scheduled sends, or lacks enough shared revisions to check agreement. Resolve those gaps before quoting a capacity number. Report missed targets and investigate them. These are experiment goals, never guaranteed service levels.

### P9.2 · Extend the existing benchmark tools

| File | Implementation |
| --- | --- |
| [backend/tools/load.py](../../backend/tools/load.py) | Add a `--game hockey` mode. Retain Grid Duel as the default. Reuse connection, sampling, timing and comparison helpers where the semantics match. |
| [backend/tools/benchmark.ps1](../../backend/tools/benchmark.ps1) | Add a `-Game hockey` parameter, pass it to the driver, and include the game, input rate and all workload sources in the environment record. Keep a fresh worker per trial and separate driver and server resource samples. |
| [backend/tools/summarize.py](../../backend/tools/summarize.py) | Label the workload, show individual trial rows, separate requested pairs from achieved concurrency and flag incomplete evidence. Keep older Grid Duel reports readable. |
| [backend/tests/unit/test_load.py](../../backend/tests/unit/test_load.py) | Add fixtures for hockey comparisons, skipped acknowledgements, rematches and timeouts. Preserve the original tests. |

Follow the [wire contract](../architecture/REFERENCE.md) in this order.

1. Create and join with `game=hockey`. Verify seats and matching match IDs. Keep invites and credentials in memory only.
2. Reply once per distinct `(match_id, ready_rev)` on each connection, including the opening hold during play. Simulated clients reply after processing a snapshot. Label this difference from the browser.
3. Schedule paddle sends from a monotonic clock independently of replies. Skip missed send slots and count them. Never send a catch-up burst. Use increasing sequence numbers per seat and match.
4. Compare full public snapshots at shared match IDs and revisions. Count revision gaps separately. Require at least one shared running revision per completed healthy match. Compare final tick, puck, serve state, paddle positions, scores, acknowledgements and outcome even if connection state changes.
5. After both seats see the result, vote twice, once per seat. Check the new match ID, reset sequence tracking and repeat readiness. Keep comparisons and pending probes bounded. Retire completed match data after aggregating it.
6. Replace the grid-specific 40-second match assumption for hockey. Bound startup, inactivity and shutdown separately. At the end of measurement stop opening rounds, allow up to 30 seconds to drain, label unfinished rounds and close both sockets. Await all tasks. Check cleanup after the server's 30-second retention window.

**Prove the driver first.** Run one complete hockey match and a rematch. Deliberately change a score in a unit fixture and require the comparator to fail. Also test a repeated revision, absent overlap, a missing ready reply, a stale acknowledgement from the previous match and a disconnect during drain.

### P9.3 · Run the matrix and write the report

| Run | Requested pairs | Warmup and measured time | Seeds |
| --- | --- | --- | --- |
| Smoke | 1 | 10 s + 60 s | 42 |
| Main | 1, 10, 25 | 30 s + 300 s at each tier | 42, 43, 44 |
| Optional limit search | 50, then 100 | Same as main | 42, 43, 44 |

Only increase load while the driver keeps up and results remain interpretable. Stop for a state disagreement, preserve the failing seed and reproduce it. The configured 100-room cap includes retained rooms. A capacity rejection alone says nothing about CPU saturation.

PowerShell commands from the repository root. Use a fresh output directory for each run.

```powershell
& ./backend/tools/benchmark.ps1 -Game hockey -Tiers @(1) -Seeds @(42) -Warmup 10 -Duration 60 -CheckRetention -Output .bench/hockey-smoke
& ./backend/tools/benchmark.ps1 -Game hockey -Tiers @(1,10,25) -Seeds @(42,43,44) -Warmup 30 -Duration 300 -CheckRetention -Output .bench/hockey-main
python -m backend.tools.summarize .bench/hockey-main
```

Write the dated report under [docs/benchmarks](../benchmarks/). Keep raw output under ignored `.bench/`. Include the commands, machine, workload, failures and these measurements for each trial.

| Question | Measurement |
| --- | --- |
| Was the load real? | Connected pairs, running rooms over time, achieved sends per second, skipped sends and driver scheduling delay |
| How responsive was it? | Send to first snapshot with the exact seat sequence in the same match. Report sample count, p50/p95/p99, exact coverage, late, skipped-over, timed-out and unfinished probes. |
| Did the server keep time? | Tick lateness, overruns, physics time and serialization time. Subtract cumulative histogram counts at window boundaries and report bucket upper bounds. |
| What did it cost? | Server and driver CPU separately, peak and post-drain resident memory, JSON payload bytes per second, queue peak and replaced snapshots. Payload bytes exclude compression and framing. |
| Did both clients agree? | Shared revisions, gaps, mismatches, completed rounds, incomplete rounds, unexpected closes and remaining rooms and sockets |

**Exit evidence** — Show every trial, including poor runs. Require zero contradictory shared states or outcomes and zero leaked rooms or sockets after expiry. Report the highest tested tier meeting the stated goals across all seeds, or say none qualified. Keep local, hosted and human-play evidence separate.

## P10 · Make one defensible performance decision

Pick the first repeatable problem in P9. If every tier meets the goals, evaluate one small trade-off and keep the simpler implementation when results overlap.

| Observation | First investigation |
| --- | --- |
| Late ticks while physics and serialization are quick | Compare event loop wake-up delay with driver lag and CPU. Check that the load generator can sustain its schedule. |
| Many skipped acknowledgements | Compare targets replaced before a tick with outgoing snapshots replaced for slow writers. A higher acknowledgement alone cannot distinguish them. |
| High CPU during sends | Compare WebSocket compression enabled and disabled on the benchmark server. Measure CPU and latency. Only claim bandwidth savings if actual transmitted bytes are measured. |
| Rising memory after repeated rounds | Repeat create, play, finish and expiry cycles. Count live rooms, tasks and retained driver snapshots before investigating allocations. |

1. State one hypothesis and a primary metric in advance. For example, disabling compression might reduce server CPU at 25 pairs.
2. Alternate baseline and candidate order across the same three seeds. Hold all other settings fixed. Compare each pair of runs and show the spread. Never average percentiles.
3. Check correctness, exact coverage, p99 latency and resource costs. Discard a change if its advantage disappears within normal variation or it breaks a correctness check.
4. Record the result, rejected alternatives and what would change the decision. Update the [decision records](../adr/README.md) before adopting a material design change.

**Exit evidence** — One table comparing both versions and one paragraph defending the decision. A well-supported decision to keep the current design is a valid result.

## P11 · Explain where the time went

Add only the measurements needed to resolve uncertainty in P10. If a comparison needs them, instrument both versions identically before rerunning it.

- In [gateway.py](../../backend/app/gateway.py) and [room.py](../../backend/app/room.py), time validated input submission to room dispatch, dispatch to tick consumption and time spent awaiting a socket send. Keep these measurements outside deterministic physics.
- In [metrics.py](../../backend/app/metrics.py), count pending targets replaced by newer valid targets separately from rejected commands and replaced outbound snapshots. Add finer timing buckets only where the existing 1 ms minimum hides useful variation.
- For suspected scheduling delay, sample expected versus actual wake-up time in one bounded process-level task. Cancel and await it on shutdown. Verify the sampler's overhead against an uninstrumented run.
- Keep metrics local. If a hosted diagnosis becomes necessary later, use infrequent aggregate logs with no raw frames, tokens or invites. Keep the Render metrics route closed.

**Exit evidence** — Trace a single movement from send through room processing to acknowledgement. Explain which delays are measured on each clock and which remain unknown. A completed socket send does not prove the browser drew the frame.

## P12 · Demonstrate failure isolation and recovery

Extend the [pressure tests](../../backend/tests/integration/test_pressure.py), [live tests](../../backend/tests/integration/test_live.py) and [room tests](../../backend/tests/unit/test_room.py). Reuse existing coverage and add hockey-specific assertions where missing.

| Scenario | Action and expected result |
| --- | --- |
| Slow player | Block one writer in room A using a test event. Verify the outbox holds one pending snapshot, stale snapshots are replaced, room B advances and acknowledges input, and the timed-out player causes only A to pause. |
| Reconnect race | Resume during the grace period. Deliver a late move and disconnect from the replaced socket. Verify the new binding, score and board survive. |
| Overload | Fill the command queue with controlled test inputs. Check the documented rejection, bounded queue, eventual disconnect cleanup and progress in another room. |
| Repeated cleanup | Repeat matches and disconnects for 30 minutes locally. Sample memory and task counts. Check rooms and sockets return to zero after expiry. Investigate sustained growth across cycles. |

Use fake clocks for deadlines and explicit events for blocked writers. Keep failure trials separate from healthy latency trials. Save one short, sanitized timeline showing the failure, unaffected room and recovery.

## P13 · Make the evidence easy to review

1. Add a GitHub Actions workflow for Python 3.12 and Node 22. Install locked dependencies, build the React client, run Ruff and pytest, then run the loopback integration suite. Add a short hockey correctness smoke test. Keep long performance trials off shared CI runners.
2. Extract timing or readiness helpers from [room.py](../../backend/app/room.py) only when a test or repeated calculation justifies it. Preserve one owner per room. Rerun the same tests before and after.
3. Add one chart of requested pairs versus p95 acknowledgement to the [README](../../README.md). Show each seed, exact coverage and achieved concurrency alongside it. Link the report and one failure test.
4. Add a two-minute demonstration to [interview notes](../INTERVIEW.md). Spend 30 seconds tracing a paddle input, 30 explaining single ownership, 30 showing the failure test and 30 defending the measured decision.

**Practice answering** “Why can a valid input disappear?”, “How do you know the benchmark client kept up?”, “Why might adding a second worker break joining?” and “Which result would make you change this design?”

**Résumé template after verification**

“Benchmarked a 30 Hz Python WebSocket game with [measured concurrent pairs] on [machine] over [duration and repeats]. Observed [p95] ms input acknowledgement at [exact coverage] with [measured disagreements] across [shared revisions compared].”

## Verification

Track one task at a time in [TODO.md](../../TODO.md). Follow the [local setup](../../README.md#run-locally) and [developer guide](../guides/DEVELOPMENT.md). At each phase boundary run the project checks from the activated environment.

```powershell
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
```

Run the relevant live, browser or benchmark checks as well. Record commands, results, limitations and the next step in the [handoff](HANDOFF.md). Follow [AGENTS.md](../../AGENTS.md) for phase review and publishing.

**Stop when you can reproduce the result, explain one trade-off and demonstrate recovery.** Keep in-memory rooms, two human players and one worker. Revisit distributed routing only if repeated measurements and an actual concurrency requirement justify it under [ADR 007](../adr/007-scale.md).
