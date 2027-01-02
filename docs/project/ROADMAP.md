# Implementation roadmap

The [tracker](../../TODO.md) holds current status. This roadmap preserves the original phase goals, including the Grid Duel prototype. [Air hockey](../README.md) replaced the browser game in P3.7. The [technical reference](../architecture/REFERENCE.md) describes current behavior. See [testing](../guides/TESTING.md) and [run history](HANDOFF.md) for evidence.

## P0 · Reproducible local skeleton

**Goal and prerequisite.** From an approved empty application tree produce a runnable process. Requires Python 3.12, a browser and preferably WSL2 Ubuntu.

- P0.1 **Create the Python project**. Add backend/app/__init__.py, backend/tests/, backend/pyproject.toml, ignored virtual environment and generated-file rules. Use pip and venv. Declare FastAPI, Uvicorn with standard extras, pytest, pytest-asyncio, HTTPX, websockets and Ruff. Capture tested versions in a reproducible requirements file. Ensure a fresh install imports each dependency.
- P0.2 **Serve a local health check**. Add backend/app/main.py with create_app(), app and lifespan. Serve GET /healthz returning HTTP 200 and {"status":"ok"} when ready. Test through TestClient including shutdown and an unknown path.
- P0.3 **Write and repeat the startup recipe**. Document fresh clone, virtual environment, install, python -m pytest -q, python -m ruff check ., python -m ruff format --check . and python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --workers 1. Repeat from a clean environment and probe with curl.

**Exit evidence.** A second shell gets the expected JSON and checks pass. Diagnose wrong interpreter, occupied port or missing WebSocket dependency before adding features. Explain ASGI lifecycle and why workers have separate memory.

## P1 · Rules without networking

**Goal and prerequisite.** P0 passing. Produce a deterministic backend/app/game.py and backend/tests/unit/test_game.py callable without a server.

- P1.1 **Model the starting board**. Define direction vectors, player and board state, initialization and bounds checks. Assert exact starts, initial occupancy, tick zero and independence of two instances.
- P1.2 **Resolve simultaneous moves**. Implement a pure step(state, turns) using the two-destination rule. Table-test straight, turn, reversal, boundary, own trail, opposing trail, same target, swap, one or both crashing and terminal immutability.
- P1.3 **Verify determinism and the limit**. Replay a seeded stream twice and compare each state. Reverse seat iteration to check order independence. Test tick 200 both safe and with impact using the [long route](../guides/TESTING.md#deterministic-fixtures). Assert two additional occupied cells on every safe step and no out-of-range writes.

**Exit evidence.** Tests pass including no-input draw on tick 28. Investigate off-by-one bounds or sequential mutation if swapping seat order changes the outcome. Explain simultaneous resolution and why a pure function is easy to replay.

## P2 · Networked rooms

**Goal and prerequisite.** P1 stable. Produce a protocol and server playable by two scripted sockets. Use a controllable monotonic clock for room tests and a real Uvicorn process for transport tests.

- P2.1 **Define v1 contracts**. Add strict protocol models and snapshot serializer. Set example frames in backend/tests/unit/test_protocol.py. Verify round trip, unique occupied indices, no token in shared frames, malformed JSON, unsupported version, forged position, invalid seq and extra keys.
- P2.2 **Implement the room owner**. Add backend/app/room.py with bounded queue, seat identities, pending turns, immutable publications and deadlines. Implement WAITING, COUNTDOWN, RUNNING and FINISHED. Before P4 active disconnect forfeits. Test tick ordering, clock stalls, ack gaps, reversed input and timers without sleeps.
- P2.3 **Implement registry and admission**. Create backend/app/registry.py. Allocate UUID, secure invite and credentials. Handle code collision, room cap and conditional cleanup. Race two joins for B, require exactly one success. Verify unknown code, expired room and two independent boards.
- P2.4 **Connect the gateway**. Mount /ws with exact origin allowlist, message and rate limits, handshake timeout, connection cap, Uvicorn size settings and private welcome. Default to `http://127.0.0.1:8000` as the accepted Origin. Update the launch recipe and live tests to select `--ws websockets --ws-max-size 512 --ws-max-queue 16`. Wire one reader and one independent latest-snapshot sender per connection. Ensure disconnect is delivered on every exit and cancel companion tasks.
- P2.5 **Exercise a live round**. Start a temporary single worker on a free loopback port. Drive create and join with two real WebSocket clients using the configured Origin. Send legal turns and verify identical shared revisions and final outcome. Repeat with two rooms and check cleanup after expiry and shutdown.

**Exit evidence.** Pass automated tests covering simultaneous joins, one full network round, isolation, rejection and lifecycle cleanup. A missing welcome, duplicate seat, stale registry entry or blocked sibling room fails the gate. Explain ownership versus shared locks, transport ordering and bounded buffers.

## P3 · Human playable milestone

**Goal and prerequisite.** P2 network gate passing. Provide a build-free browser demo and collect human evidence.

- P3.1 **Build the lobby**. Serve frontend/index.html, style and JS. Add create, enter code, copyable invite, seat label, waiting, error and new-game controls. Derive /ws from page location. Show a failed join clearly. Test two independent browser contexts and a rejected third.
- P3.2 **Render and steer**. Draw the 31×21 board with distinguishable heads and trails. Show phase, countdown, tick and result. Map arrows and WASD to directions, suppress repeat and scrolling, increment seq, ignore stale revisions and reset all local state for a new match. Check no local movement when snapshots stop.
- P3.3 **Prepare the two-device run**. Document trusted LAN setup, explicit origin, firewall scope and teardown. Smoke-test both page and WS from separate devices where possible. Verify clean forfeit and fresh room creation after leaving.
- P3.4 **Capture the human milestone**. Have two people independently steer in the same room. Record date, devices, browser versions, steps, visible steering by both, matching outcome and rematch result. Redact credentials. The owner skipped this record for the current release. Retain separate automated evidence.
- P3.5 **Add phone steering controls**. Provide on-screen direction buttons with at least 44 px touch targets. Fit the board and controls together in phone portrait and landscape. Use the same turn sender as the keyboard. Verify a touch browser and a keyboard browser can play a live round and agree on the result.
- P3.6 **Rematch without a new room**. Let both connected players choose a rematch while the final board is retained. Start a fresh board on the same invite and seats after both choose it. Verify that delayed input, repeated votes, disconnect and expiry leave the room consistent.
- P3.7 **Switch browser play to air hockey**. Support finger and mouse dragging and keyboard movement, smooth the display between server updates, and end at five goals. Test server-owned collisions and scores, local response, stalled snapshots, shared results and a same-room rematch. Use air hockey for any future two-device test.
- P3.8 **Prepare the Render playtest**. Provide a free single-worker Blueprint and dashboard instructions. Check the launch settings locally, test the hosted Origin policy and disable hosted metrics. Record any actual hosted run separately from local tests.
- P3.9 **Improve gameplay accuracy and synchronization**. Reproduce a skipped edge hit and a late block. Check moving contacts across each substep, limit preview near the puck, adapt interpolation to irregular updates and offer optional input timing and frame rate. Verify short gaps, stalls and recovery.
- P3.10 **Make the first serve playable and surface room events**. Verify control before launch, an opening return without input, rematches, and accessible pop-ups for admission failures, disconnects, recovery and results on desktop and phone.
- P3.11 **Synchronize room startup**. Wait for both screens, compensate countdown delivery delay and check live updates before the first shot. Delay either seat and verify recovery, bounded waits and playable controls.

**Human playtest criteria.** Both humans report the same final tick and outcome and can play again. Check the input method, match phase, keyboard focus, mixed ws/wss, LAN connectivity and origin mismatch if steering fails. Explain why the screens can differ briefly while the verdict agrees. P4 and P5 engineering may proceed from P3.3 if human scheduling alone blocks P3.4. The owner waived the detailed human match record for this release.

## P4 · Recovery and bounded failure

**Goal and prerequisite.** P3 browser flows available. Recover seats safely under failures and prove room independence.

- P4.1 **Implement grace and expiry**. Add PAUSED and per-seat deadlines, cumulative cap, remaining countdown, exact deadline precedence, forfeit and abandonment. Add `--ws-ping-interval 5 --ws-ping-timeout 5` to launch and live tests. Fake-clock test both disconnect orders, repeated pauses, expiry ties and no movement during pause.
- P4.2 **Fence replaced sockets**. Accept resume with a valid seat token, advance generation, evict previous connection and send private welcome then current full state. Test wrong token, duplicate resume, delayed prior commands and finally handlers, lost pending turns, ack restart and terminal retention.
- P4.3 **Recover in the browser**. Persist credentials in sessionStorage after welcome. On reload or unexpected loss retry immediately then after 0.5, 1, 2 and 4 s while eligible. Stop on explicit replacement, invalid seat, expiry or user exit. Show pause, offline and stale-room messages. Verify refresh and process restart.
- P4.4 **Test overload and cleanup**. Force a blocked sender, command saturation, malformed flood, cancelled handshake and simultaneous shutdown. Assert bounded pending data, no leaked tasks, correct close paths and continued unrelated ticks. Re-run P2/P3 disconnect checks with updated grace semantics.

**Exit evidence.** Recovery tests and a browser refresh restore the same seat and board. A stale socket cannot steer or cause a second forfeit. Watch for reconnect loops, timer extension or stale pending turns. Explain detection versus grace, generation fencing and pressure from a slow reader.

## P5 · Measurements

**Goal and prerequisite.** P4 passing. Establish a repeatable baseline before proposing performance changes.

- P5.1 **Instrument the server**. Implement local /metrics and structured logs per testing plan. Track connections, rooms by phase, tick lateness, overruns, queue pressure, sent bytes and disconnect causes. Test counters under normal and failed admissions, bounded labels and secret redaction.
- P5.2 **Build the load driver**. Add backend/tools/load.py with configurable pair count, duration, warmup, seed and server URL. Support `python backend/tools/load.py --url ws://127.0.0.1:8000/ws --pairs 1 --warmup 30 --duration 300 --seed 42`. Supply the corresponding HTTP Origin. Pair clients, steer legally, recreate finished rooms and validate common revisions, terminal outcomes and exact ack timings. Record missed samples and client health. Test one pair and a forced divergence fixture.
- P5.3 **Run and publish the baseline**. Follow the [measurement contract](../guides/TESTING.md#p5-measurement-contract) for ramp, repetition, environment capture and failure cases. Collect process CPU and memory, throughput, percentiles and raw evidence outside tracked secrets. Distinguish requested and achieved concurrency. Include time in countdown, pauses and retained rooms.
- P5.4 **Evaluate one bottleneck**. Compare observations to proposed targets. If warranted profile, change one variable and repeat identical trials. Otherwise document headroom and defer optimization. Preserve unfavorable runs and limitations.

**Exit evidence.** A reproducible report names the machine, configuration, workload, observations and limits. Correctness failures require repair and rerun. A missed speed target is a finding. Check generator saturation, reconnect churn and retention caps before attributing delays to Python. Explain percentiles, throughput and capacity limits.

## P6 · Elective durable results

**Scope decision.** The owner chose [in-memory guest matches](../adr/006-storage.md). The following tasks and checks apply only if persistent results become a requirement in a future release.

- P6.1 **Prepare optional storage**. Add optional psycopg dependency, local PostgreSQL Compose setup, environment example without credentials and db/001_match_results.sql. Verify schema on an empty database and reject invalid results.
- P6.2 **Record terminal summaries**. Emit one result per played match to the bounded worker. Implement parameterized insert, conflict handling, timeouts, retries, counters and bounded shutdown. Verify duplicate delivery leaves exactly one row.
- P6.3 **Test database loss**. Compare stored UUID and result to a played game. Restart app and read back via SQL. Stop PostgreSQL mid-match and exercise retry exhaustion and queue overflow. Repeat core tests with storage off.

**Exit evidence.** Provide setup and verification instructions, duplicate-write test and outage evidence. Diagnose blocking database calls if ticks stall. Explain the difference between deduplicating writes and guaranteeing delivery.

## P7 · Portfolio release

**Goal and prerequisite.** P4 and P5 are the engineering prerequisites. The owner skipped the detailed P3.4 record and optional P6 storage. Deliver a reproducible demonstration and defensible claims.

- P7.1 **Repeat from a fresh checkout**. Follow README in a clean checkout or a clean copy of the source tree if still unversioned. Run all default checks and optional integration tests if enabled. Exercise refresh recovery, grace expiry, parallel rooms, the terminal verdict, process restart and clean shutdown. Label automated sessions separately from human play.
- P7.2 **Reconcile documentation**. Update architecture, ADRs, demo script, testing report and interview notes to match observed behavior. Cross-check every numeric claim against recorded runs. Label unbuilt alternatives and storage status.
- P7.3 **Close the handoff**. Record final environment, revision, commands, outcomes, known issues and deferred work. Confirm no secrets or generated environments tracked. Verify checklist against evidence and link the runnable instructions.
- P7.4 **Simplify the reading path**. Put the architecture and end-to-end game flows in the [project walkthrough](../README.md). Collect interview answers, the demo script and lessons in [Interview Q&A](../INTERVIEW.md). Keep detailed contracts, tests and evidence available through those guides.
- P7.5 **Teach WebSockets from scratch**. Explain the upgrade, show how ArenaNet uses the connection, and include a local message inspection exercise and interview answers. [WebSocket guide](../WEBSOCKETS.md)

**Exit evidence.** A reader can reproduce the demo and explain one failure trace and one benchmark limitation. Fix undocumented setup dependencies, inconsistent diagrams and unverifiable claims before closing. Explain the next scaling step and what observation would trigger it.

## P8 · React frontend

**Goal and prerequisite.** Build on the working Phase 7 demo. Keep the existing two-player game, canvas controls, visuals and same-origin deployment while moving the UI to React.

- P8.1 **Migrate and verify the frontend**. Render the lobby, match information and native dialogs as components. Connect the existing canvas loop and WebSocket session to the React UI. Build with Vite and serve the output from FastAPI both locally and on the single Render service. Document setup and deployment.
- P8.2 **Separate frontend and backend directories**. Group source, dependencies, tools and tests by runtime. Preserve the single deployment and verify root-level startup, Python checks, browser scenarios and a short Grid Duel benchmark.

**Exit evidence.** Reproduce install and production build. Run Python, lint and two-context browser checks for admission, synchronized startup, keyboard and emulated touch steering, recovery, result and rematch. Keep hosted deployment and physical-device evidence separate.

## P9 through P13 · Backend evidence

Follow the [backend plan](BACKEND-PLAN.md) for the hockey matrix, one controlled experiment, the input trace, failure isolation and the CI and interview demo. P9 builds on P8.2 and the P5 runner. Each later phase uses the preceding evidence. [Workload and gates](../guides/TESTING.md#p9-hockey-measurement-contract)
