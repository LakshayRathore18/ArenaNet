# Testing and benchmarks

For commands, start with the [developer guide](DEVELOPMENT.md). For local setup and verification see the [README](../../README.md#run-locally) and [execution evidence](../project/HANDOFF.md#implementation-evidence). The numbers below define workloads, rule fixtures and proposed benchmark targets. A number may move to the results section only with a reproducible benchmark. [Roadmap](../project/ROADMAP.md) · [Protocol and rules](../architecture/REFERENCE.md)

## Deterministic fixtures

For the browser game run `python -m pytest -q backend/tests/unit/test_hockey.py`. Verify target bounds, input ordering, rail rebounds, moving strikes, goal reset, five-goal freeze, stale messages and rematch. A 900-unit/s shot offset 45.9 units must deflect at both ends. Offsets 46 and 46.1 continue straight. Check remaining rebound travel and release from a center pinch. Start with `new_rink()`. Verify a moving paddle during the opening 30-tick hold and an idle return before tick 60. With idle paddles A wins 5–3 on tick 508.

### Original Grid Duel workload

Run `python -m pytest -q backend/tests/unit/test_game.py` for [the Phase 1 tests](../../backend/tests/unit/test_game.py). They compare every state for seeds 7, 42 and 101 under reversed input order and exchanged player seats, including the winner. The turn selection and acknowledgement fixture below belongs to the Phase 2 room tests. Number moves from 1. Apply listed turns just before the numbered move. Never advance a finished game.

| Fixture | Input | Expected result |
|---|---|---|
| Symmetry | Standard starts, no turns | Last valid heads (30,6) and (0,14) at tick 27. Both crash on 28. |
| One survivor | A turns north on tick 1, B continues west | A leaves the grid on 7. B wins at (20,14). |
| Contested cell | Construct A (4,5) east, B (6,5) west, only heads occupied | Both crash. Cell (5,5) remains empty. Reversing evaluation order changes nothing. |
| Swap | A (4,5) east, B (5,5) west | Both crash into occupied cells. |
| Turn selection | Starting A receives seq 1 north, 2 west, 3 south before the first deadline | West reverses the original heading. Only south applies. A at (3,7), ack 3. Repeat without seq 3 and expect north, ack 1. |
| Simultaneous finish | From the long fixture below, change A's move 200 to north | Impact wins over the time limit. B wins and A stays on its last valid square. |

**Reachable limit fixture.** Starting from the normal board, A turns north on moves 28, 59, 90, 121, 152 and 183. On the move immediately following each north turn, steer W, E, W, E, W, E respectively. B uses the opposite direction on every change. Continue straight on all other steps. A sweeps the top rows and B sweeps the bottom. Expect a limit draw at tick 200, A at (17,0), B at (13,20) and 402 unique occupied cells. This fixture needs exact tick control. Use it for unit tests, separate from network timing.

## Network and failure matrix

Test the room with an injected monotonic clock, then separately through a real single-worker server. Use synchronization barriers for races. Vary enqueue order and record a failing seed. Give live tests bounded timeouts and always close clients and await shutdown.

| Phase | Trial | Pass condition |
|---|---|---|
| P0–P1 | Fresh install, readiness, clean shutdown, replay and swapped evaluation | Repeatable health response, all rule fixtures pass, no shared state across instances |
| P2 | Two applicants race for B, cancel a pending join, force code collision and stale room cleanup | One B at most, no lost existing room or orphan socket. Failed joins receive a defined rejection. |
| P2 | Two active rooms, stale/duplicate sequences, guessed score, invalid direction, extra fields, missing Origin, oversize input and rate excess | No forged mutation or cross-room state. Record transport refusal versus application rejection separately. |
| P2 | Advance a fake clock across several deadlines with a busy queue | One step on wake, overrun recorded, no burst. Pre-boundary and post-boundary turns go to the documented ticks. |
| P3 | Two scripted browsers and a third join attempt | Same shared snapshots and result, readable refusal for third. Automatic test only. |
| P4 | Refresh during countdown and running, restore before grace, at grace and after grace | No progress while paused. Saved countdown resumes. Expiry wins ties. At most one terminal outcome. |
| P4 | Replace a live socket, then release delayed old input and old close. Resume twice and with wrong credentials. | Only the newest valid connection steers. Old cleanup cannot evict it. No token in logs, shared frames or metrics. |
| P4 | Drop both seats with staggered deadlines. Repeat short outages to exhaust total pause budget. | No extension of an existing deadline. Abandoned if both absent at expiry. Otherwise present seat wins. |
| P4 | Block one fake send, pause a real receiver, saturate command queue, run a healthy second match | At most one queued picture per socket plus one in flight. Timed-out sends disconnect. Second game advances. OS buffers may mask a slow reader, so retain the fake-send test. |
| P4 | Explicit close, silent network loss, shutdown, kill and restart | Record detection, grace and resume separately. Restart forgets active games. Clients stop retrying stale seats and can start again. Wait through retention and verify registry, socket and task counts return to idle. |
| P5 | Feed comparator altered occupancy, duplicate revision, no shared revision, lost acknowledgements and identical samples | Flag divergence, ordering failure and insufficient evidence separately. No missing sample becomes a zero-duration success. |
| P6 if enabled | Duplicate result, conflicting result, DB unavailable, retry exhaustion, queue full, restart | One correct row per committed ID, conflicting fixture flagged, loss counted, live play independent. Run the entire default suite without DB. |

### Run the network and recovery tests

`python -m pytest -q` runs the protocol, room, registry and gateway tests alongside the game and health checks. These use an injected clock or in-process WebSockets. The [pressure tests](../../backend/tests/integration/test_pressure.py) hold a sender in an ASGI send, fill a command queue, flood a connection with malformed messages, cancel a handshake and check cleanup during shutdown. The blocked sender test checks one queued snapshot and continued ticks in a second room.

Enable `ARENA_RUN_LIVE=1` to exercise real TCP connections and transport settings. The live tests cover concurrent matches, retention, pre-upgrade refusal, fragmented oversize data, graceful shutdown, seat resume and socket replacement. The heartbeat case pauses transport reads until the server detects the missing pong, then confirms the seat still has a fresh grace window. [Local instructions](DEVELOPMENT.md#try-a-networked-match)

## Browser checks

Run the delayed join and delayed host cases with Edge on loopback. Delay the emulated phone's first sync snapshot by 700 ms and subsequent traffic by 140 ms each way. Compare the DOM timestamps for 3, 2 and 1 on the same machine. Require each difference below 120 ms. Hold live updates before tick zero or after tick six, verify the puck is centered at tick 48 and move the laptop paddle. Release the stream and verify play resumes. The fake-clock room tests also cover a missing reply, stale revisions, replaced sockets and a timeout without a winner.

Hold a drag or key through countdown and verify movement before the opening shot. A tap released during countdown must send nothing. Check dialog titles and actions for unavailable rooms, reconnects, forfeit and both players' final outcomes. Escape should return focus to the invite input after an invalid code. Verify that View result restores the rematch controls and that a new round dismisses the result.

The browser tests use independent Playwright contexts against a running server. They check invites and errors, mouse and keyboard control, a touch drag on a rotated rink, small portrait and landscape layouts, shared scores and terminal state, same-room rematch, forfeit, replacement and refresh. A mocked socket checks movement before acknowledgement, stale revision rejection and stopping after a stalled feed. Set `ARENA_BROWSER_MEASURE=1` to time focused keydown and emulated pointerdown through the first movement draw and first acknowledged draw. [Browser tests](../../frontend/tests/browser/browser.test.js) · [Run instructions](DEVELOPMENT.md#run-the-browser-tests)

The delayed-block test replays a two-tick delay with a controlled clock. Check paddle and puck separation, input through a 202 ms gap, suspension beyond 250 ms, recovery and interpolation under early and burst arrivals. The phone test checks Stats on a 320 px display. During human play, enable Stats, steer and record Input and FPS if a missed block occurs. Note whether the paddle was stationary or moving.

## Human gate

The owner waived the detailed match record for this release. Use this checklist for future human playtests. Keep automated results separate.

Use **two people with two independently focused browsers**. A laptop and a phone can play together using keyboard and touch controls. Follow the [two-device guide](TWO_DEVICE_DEMO.md) to set the server origin, verify the connection and remove the temporary firewall rule if needed.

1. A creates a room and shares just the code. B joins. Confirm seat labels, countdown and sides. A third independent context must fail to join.
2. Have each human move the paddle visibly. Confirm the other person sees it. Compare terminal tick, score, winner and reason. Both people select Rematch and verify a fresh round with the same seats.
3. At P4/P7 also reload during play, verify pause and restoration, then intentionally disconnect long enough to forfeit in a fresh round. Compare the final verdict wherever available. Exercise a second room concurrently with a scripted pair if necessary.
4. For a documented run, record the revision, date, two device/browser versions, network, actions, results and failures in the handoff. Redact credentials. Use participant labels only. A recording is optional.

## Hosted playtest checks

Run `python -m pytest -q backend/tests/integration/test_render.py` to check the assigned HTTPS origin, rejection of other origins, missing URL, explicit override and hidden metrics behind a loopback proxy. These use simulated environment variables. After [deployment](RENDER.md) check the public page, 200 from `/healthz`, 404 from `/metrics` and a live create and join on two devices. Compare phone steering on Wi-Fi and mobile data in separate games. Record freezes and the terminal tick, score, winner and rematch separately from automated results.

## P5 measurement contract

The following workload measures the original Grid Duel protocol. Use a separate driver process on loopback. No database, reload, debugger or unrelated heavy jobs. Keep server and driver measurements distinct. A colocated test shares CPU and omits internet travel time.

**Target** · Maintain 10 pairs of simulated players for a five-minute measurement window, continuously creating fresh rooms after terminal states. Seek p95 active tick lateness ≤20 ms and p95 send-to-exact-ack ≤200 ms in each of three trials. Require zero divergent shared revisions and zero contradictory outcomes. Compare at least one shared running revision and the terminal board for every completed healthy pair. Flag missing evidence. Require ≥99% of scheduled legal probes sent during stable running windows to receive an exact ack within 1 s, and report unsent probes separately. Treat a missed performance target as a result to investigate. Never waive a consistency failure.

**Load shape**

1. Prove one complete match and the comparator first. Run 1, 5 and 10 pairs in separate trials. Stagger pairs over the first 5 s. Warm up 30 s, measure 300 s, stop creating rooms and drain. Repeat each tier three times with the same documented seed list. Clear the server between trials or verify full cleanup. Keep each measured window separate.
2. Each pair creates and joins, waits for RUNNING, sends a legal straight probe every 400 ms starting 200 ms after observing RUNNING and turns once instead of going straight at the fourth probe. A turns north and B south. Continue in the new direction until terminal. Close both sockets on receipt of final state and create a fresh pair immediately. Use a seed for pair start jitter. Lost or delayed packets may change game endings. Record actual outcomes. For a separate stress case use a higher input rate or slow consumer, changing one factor at a time.
3. Schedule probes by the driver's monotonic clock independently of replies. Log late or skipped sends without catch-up bursts. Report actual concurrent connected, countdown, running, paused and retained rooms over time. The fixed-pair test slows its rematch rate when the server slows. It is a closed workload. Twenty connected players need not be twenty moving players. Never call this an arrival-rate capacity test.
4. The benchmark driver creates a new room per round, so each finished room occupies a slot for 30 s. Estimate total slots for that workload as current pairs plus completions in the last 30 s. At 10 pairs finishing every 5 s that would be about 70 slots, an illustrative calculation. Browser rematches reuse the current slot. Rejects at the configured 100-room cap measure that policy. Separate them from CPU saturation. If the driver falls behind or the desired pairs cannot be maintained, publish the shortfall and repeat after diagnosing it.
5. Rehearse failure trials separately from healthy runs. If needed, compare one change against baseline using identical thresholds, seeds, versions, topology, warmup and durations. Alternate order, include all runs, compare paired percentiles and resource cost. Retain the simpler version if benefit falls within run-to-run variation.

**Measurements**

| Quantity | Calculation and caveat |
|---|---|
| Tick delay and cost | Per active step, max(0, actual start − scheduled start) before any rebase. Time step plus serialization separately. Count overruns. Exclude pauses and waiting. |
| Input through server and back | On the same driver clock subtract send time from first receipt of a snapshot with the exact seat ack for that sequence and match. Report p50/p95/p99, counts, missing, skipped, superseded and timed-out probes. A later higher ack is insufficient. |
| Human response proxy | In an instrumented browser pair, time from keydown or emulated touch to the first movement draw and the first completed rink draw after the input acknowledgement. Use `performance.now()` on the same browser and report sample size and focus. The physical display is outside the measurement. |
| State agreement | Compare canonical public snapshot objects keyed by match_id and rev, including tick, heads, occupancy, acks and outcome. Compare overlapping revisions only. Report overlap and gaps. Compare final gameplay fields even if disconnects change the final revision. |
| Throughput | Divide sent turns, consumed turns, completed sends, application bytes and finished matches separately by measured seconds. JSON bytes exclude network framing. Count failed admissions and snapshot replacements. |
| Recovery | Record local close-to-detection where observable, server detection-to-expiry, and client reconnect-start to first restored snapshot on their respective clocks. Report success fraction before deadline. |
| Resources | Sample process CPU and resident memory once per second with OS tools or a documented test-only sampler. Include driver lag, queue high-water marks, idle baseline, peak and post-drain values. Note CPU normalization and WSL limits. |

Use loopback-only GET /metrics with aggregate JSON counters and gauges. Include open sockets, active rooms by phase, admissions by result, turns received/consumed/rejected, snapshots sent/replaced, payload bytes, command queue peak, disconnects by cause, resumes, completions, timeouts and overruns. For lateness and step duration keep cumulative histogram counts at 1, 2, 5, 10, 20, 50, 100, 200, 500 ms and overflow. Subtract start counts from end counts. Report a bucket upper bound for percentiles, never invented precision. For raw driver samples use nearest rank, sorted item ceil(p × n) counting from 1. Report individual trial percentiles and ranges, never average percentiles. An empty sample is unavailable.

Use structured lifecycle logs with timestamp, event, match UUID, phase, tick and reason where applicable. No raw messages, tokens, invite codes or high-cardinality metric labels. Keep metrics private even during LAN play. Use nonblocking or low-volume logging. [Research notes](../architecture/RESEARCH.md#engineering-evidence-and-its-limits) explain timing and workload bias.

### Reproduce the measurements

On Windows with `.venv` installed, run `& ./backend/tools/benchmark.ps1 -Output .bench/phase5-baseline`. The runner uses a fresh server for each tier and seed, polls the actual Python interpreter processes once a second and writes environment, driver and resource JSON. Use `python -m backend.tools.summarize .bench/phase5-baseline` to regenerate per-trial tables. CPU is percent of one logical core from process CPU-time deltas. Working set is resident memory. `-CheckRetention` adds a post-trial wait for all sockets and rooms to retire. To rehearse a one-pair run use `-Tiers 1 -Seeds 42 -Warmup 3 -Duration 12` with a separate output folder.

For the focused recovery drill, set `ARENA_RUN_LIVE=1` and run `python -m pytest -q -s backend/tests/integration/test_live.py -k 'resume or heartbeat'`. The tests report elapsed times on the surviving client's clock and remaining grace from the pause snapshot. The normal-close trial times resume on an already opened socket. The heartbeat trial includes opening the replacement socket.

For the current air hockey response proxy, start the normal server, set `ARENA_BROWSER_CHANNEL=msedge` and `ARENA_BROWSER_MEASURE=1`, then run `node --test --test-name-pattern='measure focused' frontend/tests/browser/browser.test.js`. The probe observes WebSocket messages and canvas drawing calls in the production build. It records the first draw with paddle movement and the first complete rink draw after receiving the input acknowledgement. The physical display and a human's input are outside this measurement.

## Results register

The [2027-01-02 hockey results](../benchmarks/2027-01-02-hockey.md) cover nine five-minute loopback trials at 1, 10 and 25 pairs, six compression comparisons, a movement trace and a separate 30-minute cleanup test.

The [air hockey checks](../project/HANDOFF.md#implementation-evidence) cover simulated desktop and mobile play, delays and recovery. The 2026-12-30 Windows Grid Duel baseline covers nine five-minute windows at 1, 5 and 10 requested pairs. The report includes the machine, source manifest, raw evidence archive and reproduction commands. [Loopback baseline](../benchmarks/2026-12-30-loopback.md)

- Record revision and dirty state, date, CPU model and core count, RAM, OS and WSL limits, Python and package versions, browser where relevant, transport settings, workers, log level, storage state, driver host and network.
- Include exact setup and trial commands, seeds, warmup, windows, actual concurrency over time, sample counts, percentiles, throughput, CPU and memory, recovery outcomes, correctness failures and excluded samples with reasons.
- Separate goals from observations. State the highest **tested** tier meeting the criteria and the first missed tier if observed. A passing highest tier establishes no maximum. Name the next experiment and any inconclusive comparisons.

## P9 hockey measurement contract

Fixed on 2027-01-02 before trials. Use Python 3.12 on loopback with a fresh [single worker](../../backend/tools/bench_server.py) and a separate Python driver. Capture date, Git base, changes and source hashes, CPU, memory, OS, packages, WebSocket settings, seed and duration. Use two simulated clients per room. Ramp pairs over five seconds. Reply once per readiness revision after decoding the snapshot. Browser paint, internet latency and human reactions are outside the experiment.

During RUNNING send every 50 ms per seat independently of acknowledgements. Use a seeded offset per seat, x = round(240 + 160 × sin(0.19 × seq + offset)), y = 620 for A and 100 for B. Skip missed slots. Reset sequences on each two-vote rematch. Track time in each phase separately. Allow up to 30 s to finish, then close and check expiry including disconnect grace. [Matrix and commands](../project/BACKEND-PLAN.md#p93--run-the-matrix-and-write-the-report)

At 10 pairs and for each other qualifying tier require all three five-minute seeds to meet p95 exact acknowledgement ≤75 ms (two ticks plus allowance), p95 tick lateness ≤20 ms and ≥95% of sends acknowledged exactly within one second. Count by scheduled slot in the window. Time from send to first same-match, same-seat exact sequence, including late exact replies in latency. Report skips separately. Reject a capacity claim for missing samples, pair loss, >1% skipped slots, missing running overlap on a completed match, a conflicting shared snapshot or result, or failed cleanup. Stop escalation on contradictions or an overloaded generator. Include poor runs. Use P5 percentile and histogram conventions. Report agreement and completions across the full connection lifetime separately from window rates.

### P10 compression experiment

Before running, predict lower server CPU when per-message deflate is disabled. Use server process CPU as a percentage of one logical core as the primary metric. At 25 connected pairs, alternate on/off, off/on and on/off for seeds 42, 43 and 44. Each trial has a fresh server, 15 s warmup and 60 s measurement. Check all P9 gates, p99 ack, driver CPU and peak resident memory. Require a consistent advantage beyond the observed spread to recommend a CPU optimization. A deployment change would also need wire-byte and remote latency evidence.

```powershell
foreach ($seed in 42,43,44) {
    $order = if ($seed -eq 43) { 'off','on' } else { 'on','off' }
    foreach ($mode in $order) {
        & ./backend/tools/benchmark.ps1 -Game hockey -Compression $mode -Tiers 25 -Seeds $seed -Warmup 15 -Duration 60 -CheckRetention -Output ".bench/compression-$seed-$mode"
    }
}
```

### P11 single movement

Set `ARENA_RUN_LIVE=1` and run `python -m pytest -q -s backend/tests/integration/test_live.py -k hockey_trace`. A fresh worker handles exactly one paddle command so its two input timing histograms each have a single observation. The trace prints the tick, driver elapsed time and histogram bounds. The send bound includes both sockets and startup traffic. Check replacements and rejections separately with `python -m pytest -q backend/tests/unit/test_hockey.py -k hockey_ack`.

## P12 failure and recovery

Run `python -m pytest -q backend/tests/integration/test_pressure.py backend/tests/unit/test_room.py`. The [blocked writer test](../../backend/tests/integration/test_pressure.py) uses an event and a one-second test send timeout. Production allows two seconds. Readiness commands enter the room directly so the blocked writer can be isolated. Game deadlines use a controlled clock.

| Event | Affected hockey room | Independent hockey room |
| --- | --- | --- |
| The writer blocks during sync | One send is in flight | Both seats complete sync |
| Tick 0 through tick 4 | One pending snapshot, five replacements over the preexisting pending state | Both views agree, ack advances through 4 |
| Send timeout | Close 1013, pause at tick 5 | Still running at tick 5 with ack 5 |
| Resume during grace | Same tick and puck, running again | No shared pause |

The full-queue test holds 32 commands in a stopped owner. Admission and input report busy. A waiting disconnect completes when the owner runs. A second hockey room acknowledges an input during the blockage. The [reconnect race](../../backend/tests/unit/test_room.py) scores a goal before disconnect, resumes twice, then delivers stale input and disconnect. Only the latest socket moves and the score survives.

### Repeated retirement

Use a dedicated PowerShell session with the virtual environment active. The optional [live test](../../backend/tests/integration/test_live.py) runs for at least 30 minutes, finishing its last cycle. The test subprocess alone adds a loopback sampling route. It counts all live asyncio tasks and room owners, and measures Python allocations via tracemalloc before and after collection. These values exclude native allocations and are separate from the benchmark's resident memory samples.

```powershell
$env:ARENA_RUN_LIVE = '1'
$env:ARENA_RUN_SOAK = '1'
python -m pytest -q -s backend/tests/integration/test_live.py -k retirement_cycles --tb=short
```

Alternate idle first-to-five matches and a disconnect during the opening hold. Check for zero rooms, sockets and owners after expiry before starting another cycle. Compare retained memory across the run and investigate growth. Keep the soak outside normal CI.

To investigate measurement overhead in that same session, run `python -m pytest -q -s backend/tests/integration/test_live.py -k idle_polling_control --tb=short`. It repeats a comparable count of metrics requests on an idle worker without the one-second spacing. [Recorded observations](../benchmarks/2027-01-02-hockey.md#retirement-and-memory)
