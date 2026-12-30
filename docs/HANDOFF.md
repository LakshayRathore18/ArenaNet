# Session handoff

**Current checkpoint · Render Blueprint validated locally. The owner reported phone lag and freezes while the laptop ran smoothly. Hosted deployment and a complete two-person result are pending.**

- The owner authorized Phase 5 on 2026-12-30. The original Grid Duel Windows loopback baseline met the targets at ten simulated pairs in three trials. [Tracker](../TODO.md) · [Baseline](benchmarks/2026-12-30-loopback.md)
- The Windows `.venv` is ready. The test servers have stopped. Use the [startup instructions](../README.md#run-locally). Playwright is separate under `tests/browser/`.
- P3.4 needs two people playing on independently focused browsers. Follow the [Render instructions](../README.md#deploy-a-render-playtest) or [LAN guide](TWO_DEVICE_DEMO.md). Drag a paddle on the phone, compare the tick, score and result on both screens and have both players choose Rematch. Add the human run receipt below.
- The next engineering phase is elective P6. If the owner selects storage, start with **P6.1** and the [storage decision](adr/006-storage.md). If the owner skips storage, record the deferral in the tracker. P3.4 is required for final signoff.

## Minimum context for the next session

Read [AGENTS.md](../AGENTS.md), [TODO.md](../TODO.md) and the requested phase. The [contract](../ARCHITECTURE.md) specifies module paths and message behavior. [Testing](TESTING.md) defines evidence. [Decisions](adr/README.md) explain constraints. If the tracker and actual files disagree, inspect the evidence, reconcile the discrepancy and record why.

## How to update this file

Replace the current checkpoint with the latest verified state. Append compact evidence below, newest first. Preserve earlier evidence or link a dated record when the file grows. Keep confidential data out. A task status belongs in the tracker alone.

| Evidence field | Record |
|---|---|
| Date, task and revision | Include local changes if no commit exists |
| Authorization and scope | Record owner approval once and later changes to scope |
| Artifacts | Files changed, relevant decision and user-visible behavior |
| Verification | Environment, literal commands, results, skipped checks and reason |
| Remaining risk | Reproduction steps for failures and smallest unblock action |
| Next action | One eligible task ID, prerequisite and first file to read |

## Implementation evidence

### 2026-12-30 · P3.8 · Render preparation based on c5e3864

- The owner requested a GitHub push of the current air hockey demo and a Render walkthrough before changing mobile controls or adding a computer opponent. The published changes include the previous P3.6 and P3.7 work documented below. P3.4 remains open. The phone report lacks a final tick, result and rematch receipt.
- Added `render.yaml` for one free Singapore service with manual code deploys, Python 3.12.13, one worker, bounded WebSocket settings and a health probe. Updated `app/main.py` to use the assigned origin and hide metrics on Render. Added `tests/test_render.py`. Updated README, architecture, tracker, roadmap, testing, interview notes and ADRs 002 and 005. Local defaults are unchanged.
- Both new tests failed on the old defaults. After the change, `python -m pytest -q tests/test_render.py tests/test_main.py tests/test_metrics.py tests/test_gateway.py --tb=short` passed 15 cases on Windows. `python -m pytest -q --tb=short` passed 120 with four opt-in skips. Repeating with `ARENA_RUN_LIVE=1` passed all 124. `python -m pip check`, `python -m ruff check .` and `python -m ruff format --check .` passed.
- `node --test tests/browser/browser.test.js` passed all ten cases with Edge, measurement enabled and `python -m tools.bench_server <port>` on loopback. Simulated `RENDER=true` and the local URL as `RENDER_EXTERNAL_URL`. The pinned legacy Uvicorn WebSocket backend still emits its known deprecation warning. Parsed the Blueprint with PyYAML, checked the start flags using Click with Uvicorn startup mocked and ran PowerShell `Test-Json` against the [Render schema](https://render.com/schema/render.yaml.json). All passed.
- No Render account deployment, Linux build, public WSS connection or physical phone latency measurement was performed. The existing client still stops preview after a 150 ms gap. Next is **P3.4** using the [hosted checks](TESTING.md#hosted-playtest-checks) after the owner deploys the Blueprint.

### 2026-12-30 · P3.7 · Air hockey · local changes based on c5e3864

- The owner reported poor phone response and slow synchronization and chose air hockey with drag controls and a five-goal win condition. [Design decision](adr/009-air-hockey.md)
- Added the deterministic 30 Hz rink in `app/hockey.py`. Updated protocol, registry, gateway and room for game-specific admission, bounded match-scoped paddle targets, full snapshots and same-room reset. The original v1 grid workload remains available for compatibility. Reworked `web/index.html`, styles, app and board. Added `web/rink.js` for drag, tap, mouse, keyboard, preview and interpolation. Updated the tracker, contract, overview, README, ADRs, roadmap, two-device guide, testing and interview notes.
- On native Windows with Python 3.12.13, `python -m pytest -q --tb=short` passed 118 with four opt-in skips. With `ARENA_RUN_LIVE=1` it passed all 122, including the new `tests/test_hockey.py`. `python -m pip check`, `python -m ruff check .`, `python -m ruff format --check .` and `git diff --check` passed.
- In `tests/browser/browser.test.js` the first phone run caught a 4 px overflow during countdown at 320×568. Reserved more vertical space. A rematch assertion sampled a fixed tick that could precede the tap. It now checks after the actual tap tick. The focused phone test then passed. With `ARENA_BROWSER_CHANNEL=msedge`, `ARENA_BROWSER_MEASURE=1` and `ARENA_BROWSER_URL` set to the loopback origin served by `python -m tools.bench_server <port>`, `node --test tests/browser/browser.test.js` passed all ten checks. Two browsers agreed on the final match and played on the same sockets again. Verified drag, portrait and landscape fit, preview before acknowledgement, stalled stream, reconnect and forfeit. Inspected the lobby and rink on mobile and desktop viewports.
- Focused input samples on loopback in ms, in trial order, from DOM event to canvas draw call. Emulated touch movement 15.8, 15.3, 12.4, 13.6, 14.7 and acknowledged draw 49.3, 31.8, 46.3, 31.0, 31.9. Keyboard movement 6.0, 4.4, 6.9, 3.2, 6.1 and acknowledged draw 22.5, 20.5, 23.7, 53.1, 39.1. The Python suite ran concurrently for part of the browser run. These samples exclude physical display time and Wi-Fi. The Phase 5 capacity matrix covers Grid Duel only.
- Next is **P3.4** with the [two-device guide](TWO_DEVICE_DEMO.md). The owner's earlier lag report concerned the previous game. No physical air hockey results yet. The laptop Wi-Fi profile was Public at the check, so testing stayed on loopback. Use a trusted private network for the two-player check. Phase 3 awaits that human receipt.

### 2026-12-30 · P3.6 · Same-room rematches · local changes based on c5e3864

- The owner reported needing a new invite after each round. The room owner now accepts one vote from each connected seat during terminal retention. A second vote starts a clean countdown with a new match UUID and the same invite, tokens and WebSocket bindings. Disconnect or replacement clears that seat's vote. The browser shows when the other player is ready and now sends turn messages scoped to the visible match. Updated `app/gateway.py`, `app/protocol.py`, `app/room.py`, `web/app.js`, `web/index.html` and `web/style.css`. The contract, roadmap, README, playtest guide, testing guide, tracker, overview and interview notes describe the revised behavior. [Rematch decision](adr/008-rematch.md)
- Focused protocol, room, gateway, pressure and metrics suites passed 68 tests. `python -m pytest -q --tb=short` passed 105 tests with four opt-in skips. On Windows with Python 3.12.13, setting `ARENA_RUN_LIVE=1` and rerunning the same command passed all 109 tests. `python -m ruff check .`, `python -m ruff format --check .` and `git diff --check` passed. Verified 126 relative file links before the final handoff entry.
- With `ARENA_BROWSER_CHANNEL=msedge`, `ARENA_BROWSER_MEASURE=1` and `ARENA_BROWSER_URL` pointed at `python -m tools.bench_server <port>` on loopback, `node --test tests/browser/browser.test.js` passed all ten checks. The touch and keyboard pair played a second round on the same connection, kept their seats and agreed on the result. The legacy load driver still models new rooms per round. The Phase 5 load matrix was not rerun for this change.
- P3.4 still needs the physical laptop-and-phone run with two people. Phase 3 is awaiting that exit evidence and the phone and rematch changes remain local. Use the [two-device guide](TWO_DEVICE_DEMO.md) to capture the shared verdict and rematch.

### 2026-12-30 · P3.5 · Phone steering · local changes based on c5e3864

- The owner requested and authorized phone controls. Added a four-arrow pad to `web/index.html` and `web/style.css`. `web/app.js` sends the same sequenced turn for a tap or keypress and disables the pad outside active play or while the connection is down. Updated the tracker, roadmap, README, overview, architecture, two-device guide, verification guide and interview notes.
- Added `tests/browser/browser.test.js` coverage for a touch-emulated phone against a keyboard player on a live loopback server. The regression first failed because there were no touch controls. A later run found that the board extended below the 568×320 landscape viewport. The compact landscape layout now places the arrows beside the board and hides the intro during a match. The focused test passed after both fixes. It also verified 320×568 portrait layout, touch targets at least 44 CSS pixels, countdown input suppression, one acknowledged turn and a shared terminal board.
- Windows native Python 3.12.13 passed `python -m pytest -q --tb=short` with 98 passed and four opt-in skips. `ARENA_RUN_LIVE=1` with `python -m pytest -q tests/test_live.py --tb=short` passed all four live socket tests. `python -m pip check`, `python -m ruff check .` and `python -m ruff format --check .` passed. With `ARENA_BROWSER_CHANNEL=msedge`, `ARENA_BROWSER_MEASURE=1` and `ARENA_BROWSER_URL` set to a temporary loopback server running `python -m tools.bench_server <port>`, `node --test tests/browser/browser.test.js` passed all ten cases. Checked 101 relative file links in the changed Markdown files.
- Next is **P3.4**, the two-person laptop-and-phone run. The automation used emulated touch in Edge on loopback. A physical phone, peer Wi-Fi access and human play still need a receipt. [Two-device guide](TWO_DEVICE_DEMO.md)

### 2026-12-30 · Phase 5 · Measurements · based on b78014a

- P5.4 compared retained occupancy against the 100-room cap and checked server CPU, driver lag, queue pressure and step time. The report records a 70-room peak, zero overruns and server use of 9.17–9.58% of one logical core at ten pairs. Kept the current runtime and retention policy for the measured workload. Updated the README, overview, architecture, testing guide, interview notes, tracker and ADR index. [Bottleneck evaluation](benchmarks/2026-12-30-loopback.md#room-slot-pressure)
- Phase gate on native Windows used Python 3.12.13, Node 22.13.1, Playwright 1.66.1 and Edge 159.0.4402.78. `python -m pytest -q --tb=short` passed 98 tests with four opt-in skips. With `ARENA_RUN_LIVE=1`, `python -m pytest -q -s --tb=short` passed all 102 tests. With `ARENA_BROWSER_CHANNEL=msedge` and `ARENA_BROWSER_MEASURE=1`, `npm.cmd --prefix tests/browser test` passed all nine cases against a local live-test server. `python -m pip check`, `python -m ruff check .`, `python -m ruff format --check .` and the local Markdown link check passed. The two-person LAN trial still needs human evidence.

- P5.3 ran `& ./tools/benchmark.ps1 -Output .bench/phase5-final` and generated tables with `python -m tools.summarize .bench/phase5-final`. All nine windows met the timing and agreement targets. The driver checked 3,100 complete rounds and 70,462 shared revisions. The separate `-CheckRetention` smoke run returned to zero rooms and sockets. The evidence archive passed integrity and source-blob checks. Recovery and focused Edge draw timings are documented in the [dated baseline](benchmarks/2026-12-30-loopback.md). Next is P5.4.

- During P5.3 the first sampler read the Windows venv redirector, which showed roughly 6 MiB and negligible CPU for both programs. The runner now samples the interpreter child. The next attempt caught a normal-close race in which the writer reached Uvicorn after the reader processed disconnect. The prior one-pair trial is preserved in `.bench/phase5-baseline-v2`. The writer now stops before that send. The pressure regression in `tests/test_pressure.py` and the gateway suite passed all 11 focused checks. The baseline ran again from a fresh server after the fix.

- P5.2 added `tools/load.py` and comparator and exact-ack tests. `python -m pytest -q tests/test_load.py` passed two cases, including forced divergence. The one-pair smoke command `& ./tools/benchmark.ps1 -Tiers 1 -Seeds 42 -Warmup 3 -Duration 12 -Output .bench/smoke-verified` checked three complete pairs and 20 exact acknowledgements. The first smoke produced valid driver evidence but PowerShell lost the child exit code. Acquiring the process handle before waiting fixed that runner failure. Ruff passed. Next is P5.3.

- P5.1 added aggregate counters, histograms and credential-free lifecycle events in `app/metrics.py` and instrumented the gateway, room and registry. `/metrics` accepts loopback clients. `python -m pytest -q tests/test_metrics.py tests/test_room.py tests/test_gateway.py tests/test_pressure.py --tb=short` passed 26 cases. The earlier TestClient teardown race recurred in the Origin case. The test now observes the server close before leaving the socket context. Ruff lint passed. Next is P5.2.

### 2026-12-30 · Phase 4 · Recovery · based on 43abe70

- P4.4 added [pressure tests](../tests/test_pressure.py) for blocked sends, command saturation, a malformed flood, cancelled admission and shutdown. The slow socket held one snapshot in flight and one pending while the healthy room advanced. Closed rooms, socket handlers and reader and writer tasks returned to idle. The [live tests](../tests/test_live.py) verified that a silent receiver triggered transport heartbeat closure and that the room granted a fresh grace period before successful resume.
- Phase gate on Windows used Python 3.12.13, Node 22.13.1, Playwright 1.66.1 and Edge 159.0.4402.78. `python -m pytest -q` passed 92 cases with four opt-in skips. With `ARENA_RUN_LIVE=1`, `python -m pytest -q --tb=short` passed all 96 Python cases. With `ARENA_BROWSER_CHANNEL=msedge` and `ARENA_BROWSER_URL` pointing to the loopback live-test launcher, `npm.cmd --prefix tests/browser test` passed eight cases, including replacement without a retry from the old tab. `python -m pip check`, `python -m ruff check .`, `python -m ruff format --check .` and the local Markdown link check passed. The initial TestClient teardown cancellation did not recur in the phase checks or twelve focused reruns. Updated [testing](TESTING.md) and [interview notes](INTERVIEW.md). Human LAN play and performance measurements remain unverified. Next eligible engineering task is P5.1.

- P4.3 added tab-scoped credentials, reconnect with bounded retries and visible pause, reconnect and stale-room feedback in `web/app.js`. All seven tests passed with `ARENA_BROWSER_CHANNEL=msedge` and `node --test tests/browser/browser.test.js` against the loopback live-test launcher. Edge exited inside the sandbox before any cases ran. The suite passed with local browser launch outside the sandbox. A separate Playwright check stopped Uvicorn during a live round and restarted it on the same port. Both tabs cleared their stale seats after rejection and a new room opened. Updated the setup, session contract, demo guide, overview and ADR 005. Next is P4.4, overload and cleanup.

- P4.2 added strict `resume` frames and room-owner admission for valid credentials. The fresh outbox acts as the seat generation, so delayed commands holding an old outbox cannot affect the new binding. Replacement closes the old WebSocket with 4001. New connections receive a private welcome with the consumed sequence, then a full snapshot. `python -m pytest -q tests/test_room.py tests/test_registry.py tests/test_protocol.py tests/test_gateway.py --tb=short` passed 58 cases. With `ARENA_RUN_LIVE=1`, `python -m pytest -q tests/test_live.py -k resume --tb=short` passed the loopback resume and replacement case. Ruff lint passed. Next is P4.3, browser refresh and retry.

- P4.1 added room pause, individual 10 s grace deadlines, a 30 s cumulative pause budget, expiry precedence and terminal abandonment. Updated the run commands and live harness to use 5 s WebSocket ping interval and timeout. `python -m pytest -q tests/test_room.py tests/test_gateway.py --tb=short` passed 16 cases. Ruff lint passed. The initial baseline encountered a WebSocket TestClient teardown cancellation. The focused rerun passed. Next is P4.2, wiring seat resume through admission.

### 2026-12-30 · Phase 3 · Browser demo · based on c20e9fe

- P3.4 could only be verified through a two-person run. Two people on independently focused devices were unavailable in this session. The next step is to record their steering, matching tick and verdict, and rematch using the [two-device guide](TWO_DEVICE_DEMO.md).
- Final checks on Windows used Python 3.12.13, Node 22.13.1, Playwright 1.66.1 and Edge 159.0.4402.78. `$env:ARENA_BROWSER_CHANNEL='msedge'` and `npm.cmd --prefix tests/browser test` passed all five browser cases. The final viewport check fit the entire board at 1280×720. `$env:ARENA_RUN_LIVE='1'` and `python -m pytest -q --tb=short` passed all 79 Python cases, including the live transport tests. Pip, Ruff lint and Ruff format checks passed. Updated README, overview, architecture, verification and interview notes to describe the browser and separate human evidence.

- P3.3 added the [two-device guide](TWO_DEVICE_DEMO.md) with exact Origin configuration, a narrowly scoped Windows firewall rule and teardown. Two independent Edge contexts on the same Windows host loaded the page and connected over loopback. Leaving an active match awarded the remaining seat a forfeit. The remaining player then created a fresh room at tick zero. The clipboard fallback also selected the invite for manual copying. LAN reachability and firewall changes were not exercised.

- P3.2 added the board renderer, countdown and keyboard input to `web/` and extended the [browser tests](../tests/browser/browser.test.js). Four cases passed. Both browsers steered with different key sets and drew the same terminal board. A viewport at 390 px had no horizontal overflow. A mocked socket verified increasing sequences, ignored key repeats, stale and foreign snapshots, and kept the board fixed through 400 ms without a new snapshot. The server still decides the winner and the browser stores no resume credential until Phase 4.

- The owner authorized Phase 3. P3.1 added the static lobby in `web/`, same-origin routes in `app/main.py`, and route coverage in `tests/test_main.py`. Three route tests passed. Two headless Edge tests verified creation, clipboard copy, join from a separate context, third-player refusal, invalid codes and recovery from an unavailable invite. The optional Node test runner and locked Playwright dependency live under `tests/browser/`. The Python runtime gained no dependencies.

### 2026-12-30 · Phase 2 · Networked rooms · Windows Python 3.12.13 · based on 6e96b18

- P2.5 added [live tests](../tests/test_live.py). With `$env:ARENA_RUN_LIVE='1'`, `python -m pytest -q tests/test_live.py --tb=short` passed both tests on Windows using temporary one-worker Uvicorn processes on loopback. Both matches consumed both submitted turns, agreed on overlapping revisions and ended with opposite winners. Rejoining during retention returned `full`. After expiry the sockets closed and both invites returned `unavailable`. A missing Origin yielded HTTP 403 and a fragmented oversized message closed with 1009. Shutdown with a waiting room closed the socket with 1012 and cleared the room registry, tasks and connection count.
- The sandbox blocked loopback in the first run, so the live suite ran with loopback access. The first run with access revealed a race in the test harness. The harness now reports its port after Uvicorn starts listening. The default test suite uses no network and skips the two opt-in cases.
- Updated README, overview, architecture, verification, interview notes, tracker and ADRs 003–005 to document the delivery. Declared Pydantic as a direct dependency in `pyproject.toml` using the existing pin. `python -m pip check` reported no broken requirements. `python -m pytest -q` passed 76 cases with 2 opt-in skips. Ruff lint and format checks passed. Verified 109 local Markdown links and anchors. Test evidence is limited to native Windows loopback and automated clients.

- P2.4 added `app/gateway.py`, mounted `/ws` through the FastAPI lifespan and documented the launch settings in README. [Gateway tests](../tests/test_gateway.py) passed all seven cases for Origin, private welcome, rejection, handshake capacity, timeout and rate limits. Ruff lint and formatting passed. The pinned legacy Uvicorn WebSocket backend exposes both transport bounds specified in the plan. Uvicorn marks this backend deprecated. Recheck buffer controls when upgrading. [Uvicorn settings](https://uvicorn.dev/settings/#implementation)

- P2.3 added `app/registry.py` and [registry tests](../tests/test_registry.py). Invitations and seat credentials use separate random values, and room retirement removes only its own entry. Four focused tests passed, including a two-join race, cancelled admission, code collision, capacity and expiry. Ruff lint and formatting passed.

- P2.2 added `app/room.py` and [room tests](../tests/test_room.py). The owner enforces monotonic deadlines, supersedes pending turns by sequence, publishes immutable snapshots and handles forfeits and retention. Six focused tests passed, including expiration at a boundary, one step after a clock stall and reliable disconnect with a full queue. Ruff lint and formatting passed.

- P2.1 added strict v1 client frames and compact public and private serializers in `app/protocol.py`, with [protocol tests](../tests/test_protocol.py). The focused suite passed 29 cases. Ruff lint passed and the two files were formatted. The initial Phase 1 suite also passed all 30 cases before the change.

### 2026-12-30 · Phase 1 · Windows Python 3.12.13, based on 8fd2d03

- P1.3 added seeded replays, swapped seats, entry into a departing head's cell and the two 200-tick fixtures to `tests/test_game.py`. The safe route filled 402 cells and drew. Turning A north on move 200 filled 401 cells and awarded B a collision win. Checked every tick for in-bounds occupancy. The focused suite passed all 28 cases.
- Added replay instructions in README and updated the overview, architecture, testing plan, interview journal and tracker. Ran both README examples in Python and observed the draw on 28 and B winning on 7. Verified local Markdown links. `python -m pytest -q` passed all 30 tests. `python -m ruff check .` and `python -m ruff format --check .` passed. No networked match, human trial or benchmark was run.

- P1.2 added `step` and reversal handling in `app/game.py` and movement, collision, invalid input and terminal tests in `tests/test_game.py`. `python -m pytest -q tests/test_game.py` passed 22 cases including the no-input draw on tick 28. `python -m ruff check app tests` and `python -m ruff format --check app tests` passed.

- P1.1 added frozen players, state and outcomes, direction vectors, initial occupancy and bounds in `app/game.py`. `python -m pytest -q tests/test_game.py` passed 10 cases covering initialization, independence, corners and edges.

- Confirmed a clean branch and reran `python -m pip check`, `python -m pytest -q` (2 passed), `python -m ruff check .` and `python -m ruff format --check .` in `.venv`. Marked ADR 001 and the ADR index for the adopted rules.

### 2026-12-30 · Phase 0 GitHub setup

The owner requested a GitHub update after each completed phase. Initialized Git on main, connected the empty public [ArenaNet repository](https://github.com/LakshayRathore18/ArenaNet) as origin, replaced the README clone placeholder and recorded the workflow in AGENTS.md. Use Git history for phase commit IDs. Verify each push against the remote branch.

### 2026-12-30 · P0.3 · local workspace

- Added setup and troubleshooting to [README](../README.md#run-locally), linked the health checks from [testing](TESTING.md), and documented ASGI lifespan and process isolation in the [interview journal](INTERVIEW.md#engineering-journal). Updated [TODO](../TODO.md) after verification.
- Repeated the Windows PowerShell setup in a separate environment with `& "$HOME\miniconda3\envs\multiocr\python.exe" -m venv .venv-repro` and `$env:Path = "$PWD\.venv-repro\Scripts;$env:Path"`. Ran `python -m pip install -r requirements.txt --disable-pip-version-check --quiet`. The P0.1 import check and `python -m pip check` passed. Both environments had identical `python -m pip freeze` output.
- In that clean environment, `python -m pytest -q` reported 2 passed. `python -m ruff check .` and `python -m ruff format --check .` passed.
- Ran `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1`. The sandboxed server announced startup but curl could not connect. Repeated outside the sandbox, still bound to loopback. In another shell `curl.exe -i http://127.0.0.1:8000/healthz` returned HTTP 200 and `{"status":"ok"}`. Repeating for `/` and `/missing` returned 404. Ctrl+C produced “Application shutdown complete” and “Finished server process”. PowerShell reported exit code 1 on interrupt. Removed the temporary `.venv-repro` after comparing pins.
- Tested native Windows only. WSL needs Python 3.12 and venv before the Linux recipe can be verified. At verification time the project had no Git remote, so the repeat used fresh dependencies in the existing workspace. No benchmark or multiplayer trial applies at this phase.

### 2026-12-30 · P0.2 · local workspace

- Added the FastAPI factory, ASGI lifespan and readiness endpoint in `app/main.py`. Added `tests/test_main.py` for readiness before startup (503), during service (200 with exact JSON), shutdown state and a missing route (404).
- `python -m pytest -q` passed both tests. Set `asyncio_default_fixture_loop_scope` in `pyproject.toml` to give each future async test fixture a function-scoped loop after pytest-asyncio warned about its changing default. Repeated with `python -W error -m pytest -q` and both passed. `python -m ruff check .` and `python -m ruff format --check .` passed.

### 2026-12-30 · P0.1 · local workspace without Git metadata

- Added `app/__init__.py`, `tests/`, `.gitignore`, `pyproject.toml` and `requirements.txt`. Created a project-only `.venv`. Updated the scope in README, overview, architecture, tracker, ADR index and ADR 002. AGENTS now explicitly requires documenting every change.
- WSL2 Ubuntu 22.04 offered Python 3.10.12 without pip. Windows defaulted to 3.13.13. Used the existing Windows 3.12.13 interpreter via `& "$HOME\miniconda3\envs\multiocr\python.exe" -m venv .venv`. Only the new environment received packages.
- Installed the declared packages with pip after a sandbox DNS failure. Starlette 1.11.2 warned on the older HTTPX client. Switched to `httpx2`, removed the older client and its unused dependencies and captured `python -m pip freeze` with Uvicorn's standard extra and platform markers. The Linux-only uvloop pin remains untested.
- In the venv, `python -m pip check` reported no broken requirements. `python -W error -c "import app, fastapi, uvicorn, websockets, pytest, pytest_asyncio, httpx2, ruff; from fastapi.testclient import TestClient"` passed. `python -m ruff --version` returned 0.17.8.
