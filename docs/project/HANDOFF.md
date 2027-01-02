# Session handoff

**Current checkpoint · Backend plan verified locally through Phase 13.** Use the [project tracker](../../TODO.md) for status. Sync the [Render commands](../guides/RENDER.md#updating-an-existing-service) before any manual deployment.

- [Run locally](../../README.md#run-locally) · [How the game works](../README.md) · [Deployment](../guides/RENDER.md) · [Test commands](../guides/DEVELOPMENT.md)
- Start with the [project walkthrough](../README.md), [WebSocket guide](../WEBSOCKETS.md) or [interview Q&A](../INTERVIEW.md). The [testing guide](../guides/TESTING.md) is under developer guides.
- Keep rooms in one process. The owner chose human opponents and in-memory play. Use the [hockey results](../benchmarks/2027-01-02-hockey.md) for local WebSocket performance. The original [Grid Duel baseline](../benchmarks/2026-12-30-loopback.md) applies only to that workload.
- Earlier entries below preserve historical commands and decisions. Python tests now live under [backend/tests](../../backend/tests/) and Playwright under [frontend/tests/browser](../../frontend/tests/browser/).

## Minimum context for the next session

Read [AGENTS.md](../../AGENTS.md), [TODO.md](../../TODO.md) and the requested phase. The [contract](../architecture/REFERENCE.md) specifies module paths and message behavior. [Testing](../guides/TESTING.md) defines evidence. [Decisions](../adr/README.md) explain constraints. If the tracker and actual files disagree, inspect the evidence, reconcile the discrepancy and record why.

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

### 2027-01-02 · P13.1 · Backend plan verified locally through Phase 13.

Verified [Phase 12](https://github.com/LakshayRathore18/ArenaNet/commit/88c2907) on main. Added [CI](../../.github/workflows/verify.yml), checked the hockey acknowledgement from both sockets in test_live.py and updated the developer and testing guides. The README chart comes from the nine raw P9 trials. Added the [two-minute demo and résumé bullet](../INTERVIEW.md#two-minute-backend-demo) and linked the backend plan to the report. No further room helper was needed.

On Windows with Python 3.12.13 and Node 22.13.1, ran `python -m pip install -r backend/requirements.txt --no-index`, `python -m pip check`, `npm.cmd ci --prefix frontend --include=dev --prefer-offline --no-audit`, `npm.cmd --prefix frontend run build`, both Ruff commands and `python -m pytest -q --tb=short` (143 passed, seven opt-in skips). With `ARENA_RUN_LIVE=1`, the workflow's two pytest selections passed one hockey trace and four other live tests. The two P12 memory tests stay outside CI. Rehearsed both commands in the interview demo. Parsed the workflow YAML, checked links and SVG, rendered the chart in headless Edge and reviewed the plotted rows. No browser gameplay changes, hosted load test, human play or deployment. The measurements describe the P9 revision. No next eligible ID.

### 2027-01-02 · P12.1 · Verified failure isolation and 38 retirement cycles.

Verified [Phase 11](https://github.com/LakshayRathore18/ArenaNet/commit/5b3bde8) on remote main. Extended test_pressure.py, test_live.py and test_room.py. Updated the testing guide, [evidence](../benchmarks/2027-01-02-hockey.md#retirement-and-memory) and interview notes. The initial common pressure assertion overcounted Grid Duel replacements by one. Corrected it using the initial queue size. All 21 focused pressure and room tests passed.

Ran the [30-minute test and idle control](../guides/TESTING.md#repeated-retirement) separately. Both passed. Owners, rooms and sockets cleared every cycle. Traced memory rose 49 KiB with slowing growth. The control also grew. The residual is unresolved. Default `python -m pytest -q --tb=short` passed 143, skipped seven opt-in tests. Ruff checks, relative links, SVG and diff checks passed. No production endpoint added. Next P13.1, wire CI and publish the review path.

### 2027-01-02 · P11.1 · Traced hockey input and counted replacements.

Verified [Phase 10](https://github.com/LakshayRathore18/ArenaNet/commit/2ab1c32) on remote main. Added dispatch, pending and send timings, finer buckets and pending target replacement counts in gateway.py, room.py and metrics.py. Updated the contract, testing guide and interview notes. The [report](../benchmarks/2027-01-02-hockey.md#following-a-movement) contains the live trace and a separate 60 s diagnostic command. One input was acknowledged in 46.81 ms. No scheduling sampler added because the matrix met its deadline targets.

The focused hockey tests and `ARENA_RUN_LIVE=1` with `python -m pytest -q --tb=short` passed (146). Ruff lint and formatting, local link and SVG checks and diff checks passed. No frontend, protocol or Render change. Next P12.1, exercise pressure, recovery and repeated retirement.

### 2027-01-02 · P10.1 · Retained the current compression default.

Published P9 at [e1c60ca](https://github.com/LakshayRathore18/ArenaNet/commit/e1c60ca) and verified remote main. Added a benchmark-only switch in backend/tools/bench_server.py and benchmark.ps1. Ran the [alternating six trials](../guides/TESTING.md#p10-compression-experiment), summarized every directory with backend.tools.summarize and updated the [report](../benchmarks/2027-01-02-hockey.md#compression-experiment) and interview notes. CPU changes reversed across seeds. Wire bytes remain unknown.

`python -m pytest -q --tb=short` passed 141 with four opt-in skips. Both Ruff checks, local link and SVG checks and diff checks passed. Six fresh loopback servers exercised the transport. Browser and hosted runs were outside this benchmark-only change. Next P11.1, separate pending inputs from outbound replacement and trace an acknowledgement.

### 2027-01-02 · P9.3 · Hockey matrix on ee28277

Ran both PowerShell commands and the summary in the [dated report](../benchmarks/2027-01-02-hockey.md#reproduce) with the Windows project environment. All nine trials passed. Verified the environment manifest against Git blobs. The 25-pair tier held 50 sockets and compared 707,723 shared revisions with zero disagreements. Ten rounds at that tier reached the drain limit. No room or socket leaks. The report, developer guide, walkthrough and interview notes distinguish local and hosted evidence.

With `ARENA_RUN_LIVE=1`, `python -m pytest -q --tb=short` passed 145. `python -m ruff check .`, `python -m ruff format --check .`, `git diff --check` and local `python .bench/links.py` (relative paths, anchors, SVG parsing) passed. No changed game UI or deployment. Uvicorn still warns about its WebSocket backend. Next P10.1, test the CPU cost of compression.

### 2027-01-02 · P9.1–2 · Hockey workload and driver on ee28277

Fixed gates in [Testing](../guides/TESTING.md#p9-hockey-measurement-contract) and linked the plan from the roadmap. Extended backend/tools/{load.py,benchmark.ps1,summarize.py} and backend/tests/unit/test_load.py. Seven driver tests passed via `python -m pytest -q backend/tests/unit/test_load.py`, including changed score, duplicate revision, missing overlap, old ack, readiness failure and disconnect in drain. `python -m backend.tools.summarize .bench/p82-layout` still read the older Grid Duel run.

The [smoke command](BACKEND-PLAN.md#p93--run-the-matrix-and-write-the-report) and `python -m backend.tools.summarize .bench/hockey-smoke` gave five completed rounds, 2,260 shared revisions, zero errors and zero retained rooms or sockets. The initial Windows clock quantized latencies. Switched the driver to monotonic perf_counter for the main matrix, preserving server deadlines. Allow 43 seconds to verify expiry if disconnect grace precedes retention. Next P9.3.

### 2027-01-02 · Backend authorization on ee28277

The owner instructed us to start and complete the [backend plan](BACKEND-PLAN.md), maintain documentation and pushes and produce measured résumé evidence. This approves P9–P13, including local load and failure trials. Preserve the one-worker, in-memory game and manual deployment.

### 2026-12-31 · P8.2 · Repository layout based on fc4cfbf

**Scope.** The owner explicitly approved reorganizing and verifying the repository. Performance work remains a separate proposal. The single service, protocol and gameplay are unchanged.

**Files.** Grouped Python source, dependencies, unit and integration tests and measurement tools under `backend/`. Moved Vite, React and browser tests into `frontend/` with canvas and input under `src/game/`. Updated FastAPI's static directory, the Vite entry, browser replay, root `pytest.ini`, subprocess working directories, benchmark paths and `render.yaml`. Updated the README, contributor map, walkthrough, interview notes, guides, reference, roadmap and test links. Historical commands below describe their original revisions.

**Verification.** On Windows with Python 3.12.13 and Node 22.13.1, checked existing pins with `python -m pip install -r backend/requirements.txt --no-index`. Ran `npm.cmd ci --prefix frontend --include=dev --prefer-offline --no-audit`, `npm.cmd --prefix frontend run build` and `npm.cmd ci --prefix frontend/tests/browser --prefer-offline --no-audit`. With `ARENA_RUN_LIVE=1`, `python -m pytest -q --tb=short` passed all 140. Also passed `python -m pip check`, `python -m ruff check .` and `python -m ruff format --check .`.

**Browser.** With `ARENA_BROWSER_CHANNEL=msedge` and `ARENA_BROWSER_MEASURE=1`, `npm.cmd --prefix frontend/tests/browser test` passed all 13 against the production bundle on loopback with simulated Render settings. The first test harness left a server log pipe unread and nine scenarios timed out. Redirecting logs to a temporary file fixed the rerun without application changes. Checked the Blueprint start arguments on loopback, health, HTML and both built assets. The Vite proxy passed `node --test --test-name-pattern="the lobby admits|unknown invites" frontend/tests/browser/browser.test.js` on port 5173.

**Tools.** Ran `& ./backend/tools/benchmark.ps1 -Tiers 1 -Seeds 42 -Warmup 3 -Duration 12 -CheckRetention -Output .bench/p82-layout` and `python -m backend.tools.summarize .bench/p82-layout`. The Grid Duel path check compared three rounds with no consistency errors and cleared rooms and sockets. Checked relative Markdown links, anchors and the existing SVG. No images changed.

**Limits and next action.** The Uvicorn WebSocket backend still warns about deprecation. No hosted deployment or physical phone test was performed. No next task ID is scheduled.

### 2026-12-31 · P8.1 · React migration based on 238c162

**Scope.** The owner approved the proposal to move the existing frontend to React and Vite, retain the current design and controls, and keep FastAPI and the WebSocket on the same origin. This adopts a frontend build step under [ADR 010](../adr/010-react-client.md).

**Files.** Added `web/main.jsx`, `web/notice.jsx`, `web/session.js` and Vite configuration with locked npm dependencies. Replaced the old page bootstrapping and bound the rink to React refs. Changed `app/main.py` to serve the built client and `render.yaml` to build it. Updated route and browser tests, local setup, architecture, WebSocket guide, deployment instructions and interview notes. The browser probes use the production entry URL and native drawing calls. The isolated rink replay supplies its own draw callback.

**Verification.** On Windows with Python 3.12.13 and Node 22.13.1, `npm.cmd ci --prefix web --include=dev` and `npm.cmd --prefix web run build` passed. The rebuilt asset names matched the Playwright run. With `ARENA_RUN_LIVE=1`, `python -m pytest -q --tb=short` passed all 140. `python -m pip check`, `python -m ruff check .` and `python -m ruff format --check .` passed. The pre-migration baseline had one intermittent TestClient teardown error. The focused gateway rerun and final live-enabled run passed.

**Browser.** With `ARENA_BROWSER_CHANNEL=msedge` and `ARENA_BROWSER_MEASURE=1`, `node --test tests/browser/browser.test.js` passed all 13 against one loopback worker serving the production bundle with simulated Render settings. Both delayed-start cases held the puck at center on tick 48. A separate Vite dev run on port 5173 proxied `/ws` to FastAPI on port 8000 and passed the two admission and unavailable-invite tests. Checked relative documentation links and anchors and `git diff --check`.

**Limits and next action.** The existing Uvicorn WebSocket deprecation warning remains. Browser evidence used emulated touch and two local contexts. Physical phone play and hosted deployment were outside this verification. No further task ID is scheduled. For release, sync the Blueprint and deploy manually between games.

### 2026-12-31 · P7.5 · WebSocket guide based on a6eb7c2

**Scope.** The owner requested a beginner-friendly, technical WebSocket guide for understanding ArenaNet and preparing for interviews, and authorized pushing it to GitHub `main`.

**Files.** Added [docs/WEBSOCKETS.md](../WEBSOCKETS.md) with HTTP basics, the upgrade and admission flow, a sample paddle message, recovery, a local DevTools exercise and 12 interview questions. Linked it from the root README, project walkthrough, interview guide and roadmap. Updated the tracker and this handoff.

**Verification.** With `ARENA_RUN_LIVE=1`, `python -m pytest -q` passed all 139 tests on Windows with Python 3.12.13. Both Ruff checks passed. A local Python script checked Markdown links and anchors and parsed the guide's example using `app.protocol.parse_frame`. Compared general protocol and DevTools explanations with RFC 6455, MDN and Chrome's documentation. A Playwright trace in two Edge contexts checked the actual `101` upgrade, welcome, waiting and running snapshots, a paddle acknowledgement on both screens, updates without further input and refresh resume. The first mouse-drag probe did not observe the expected acknowledgement. The rerun brought the host to the foreground and used a single click, as documented. The trace printed only message types and check outcomes.

**Limits and next action.** The browser trace used loopback and browser automation. The hosted service and a physical phone were outside this documentation check. No further task ID is scheduled.

### 2026-12-31 · P7.4 · Documentation follow-up based on 9703f63

**Scope.** The owner requested fewer main documents, with an easy explanation of the whole project in one file and interview answers in another. The owner then authorized publishing this documentation follow-up on GitHub `main`.

**Files.** Merged the docs index and architecture walkthrough into [docs/README.md](../README.md), covering the browser, backend, gameplay, recovery and deployment flows. Moved the interview file to [docs/INTERVIEW.md](../INTERVIEW.md) and added 50 questions with answers. Kept the demo script and engineering journal there. Moved the test scenarios to [docs/guides/TESTING.md](../guides/TESTING.md) so the top of `docs/` has only the two main files. Updated the root README, contributor instructions, tracker, roadmap and inbound links from supporting docs.

**Verification.** On Windows with Python 3.12.13, `python -m pytest -q` passed 135 with four opt-in skips. `python -m ruff check .`, `python -m ruff format --check .` and `git diff --check` passed. A local Python script checked relative links, heading anchors and image paths across the Markdown files. Rendered all four Mermaid diagrams in Edge at 375 px using Mermaid 11.17.2 and Playwright. The reused room-flow SVG matched the previous revision byte for byte. Setup and test commands were retained.

**Limits and next action.** Browser gameplay, live sockets, the load benchmark and human play were outside this documentation check. The Phase 7 documentation follow-up requires only a GitHub update. No further task ID is scheduled.

### 2026-12-30 to 2026-12-31 · Phase 7 · Repository and documentation release based on e22e2ef

**Scope.** The owner requested repository organization, a README with the live site and photos, updated project files and a straightforward architecture explanation. The owner explicitly skipped the P3.4 match record after testing. We have no verified human score, tick or browser versions. The captures below are a separate automated session.

**Files.** Updated `README.md`, `AGENTS.md` and `TODO.md`. Moved overview material into a documentation index and architecture walkthrough, since merged into the [project walkthrough](../README.md). Grouped the technical reference and research under `docs/architecture/`, player and developer instructions under `docs/guides/`, and project records under `docs/project/`. Updated testing, decision links, the in-memory storage decision, benchmark scope and interview script. Added three screenshots and one SVG in `docs/assets/`. Moved twelve Python test files and made one WebSocket test wait for its close frame before teardown.

**Clean setup and checks.** Used a fresh Git index export with the reorganized tests on Windows, Python 3.12.13, Node 22.13.1 and Edge 159.0.4402.78. Compared the 37 runtime, configuration, test and tool files with the working tree.

- Ran `python -m venv .venv`, `python -m pip install -r requirements.txt`, `python -m pip check` and `npm.cmd ci --prefix tests/browser`. An early test command ran before pip finished and could not import pytest. After installation, dependency checks passed. The [README command](../../README.md#run-locally) served the lobby and health check at 127.0.0.1:8000.
- `python -m pytest -q --tb=short` passed 135 with four opt-in skips. With `ARENA_RUN_LIVE=1` all 139 passed, including concurrent rooms, recovery and shutdown. `python -m ruff check .` and `python -m ruff format --check .` passed.
- A later workspace run hit an intermittent `CancelledError` in `test_idle_handshake_uses_capacity_and_expires` when TestClient tore down the new socket after its welcome. The test now reads the waiting snapshot and observes a server-driven close, using the same pattern as the neighboring gateway test. Six focused reruns and all 139 Python tests with live sockets enabled passed after the change. Ruff lint and formatting checks passed.
- `node --test tests/browser/browser.test.js` passed all 13 with `ARENA_BROWSER_CHANNEL=msedge`, `ARENA_BROWSER_MEASURE=1` and `ARENA_BROWSER_URL` pointing to a temporary loopback server configured as in P3.8. Coverage included delayed startup on either seat, refresh, forfeit, terminal agreement and rematch.
- Replayed `step(state, {})` from `new_rink()` until A won 5–3 on tick 508. Started `python -m tools.bench_server <port>` twice on the same loopback port. After restart, resume for the previous seat returned unavailable. Both processes exited cleanly.
- Opened the live game with two isolated Edge contexts and captured the lobby and both sides at tick 41. Inspected the images for private information. Previewed the README, rendered all four Mermaid diagrams locally and checked relative links, heading anchors and image paths. Preview tools were isolated from the application dependencies.

**Limits and next action.** Linux, WSL and macOS were not exercised. The pinned Uvicorn WebSocket implementation still emits its existing deprecation warning. The original load study was not repeated. There is no hosted capacity claim. This change needs no Render deployment. No further task ID is scheduled. Use the [tracker](../../TODO.md) for the next owner request.

### 2026-12-30 · P3.4 · Hosted startup check after e22e2ef

- The owner reported successful verification after the Render deployment. PowerShell `Invoke-WebRequest` against `https://arenanet.onrender.com` returned 200 for `/static/app.js` with `confirmAfterDraw` present and the previous receipt-based timer absent. `/healthz` returned 200 with status ok. `/metrics` returned 404 as intended.
- Updated this handoff only. No runtime changes or new gameplay tests. These checks do not establish the outcome of a two-person match. Next is **P3.4**. Record the devices, browser versions, network, steering by both people, final tick, score, winner and rematch from the [human playtest](../guides/TESTING.md#human-gate).

### 2026-12-30 · P3.11 · Two-screen startup based on 6007fb3

- The owner reported mismatched countdowns and one frozen screen at the start of each game. This follow-up covers join and rematch startup. Updated `app/room.py`, `app/protocol.py`, `app/gateway.py`, `app/metrics.py`, `web/app.js`, `web/rink.js`, `web/notice.js`, the hockey, protocol and browser tests, ADR 009, architecture, README, tracker, roadmap, testing and interview notes.
- Both browsers confirm rendering before the room schedules the countdown. The room estimates each delivery delay, refreshes the time remaining and waits for both live streams before releasing the opening puck. Missing replies allow a bounded wait and a rematch without awarding a goal. Keep both game tabs visible.
- On Windows with Python 3.12 in the virtual environment, `python -m pytest -q tests/test_hockey.py tests/test_protocol.py --tb=short` passed 67. `python -m pytest -q --tb=short` passed 135 with four opt-in skips. With `ARENA_RUN_LIVE=1` all 139 passed. `python -m ruff check .` and `python -m ruff format --check .` passed.
- Ran `node --test tests/browser/browser.test.js` with Edge and measurement enabled against a temporary loopback server with simulated Render settings. All 13 passed. With a 700 ms initial snapshot delay, 140 ms each way thereafter and live updates blocked, the previous guest test saw 722/726/716 ms between corresponding digits and the puck at (253.2, 504) on tick 48. Final DOM differences for 3/2/1 were 0/17/16 ms with the guest delayed and 17/17/0 ms with the host delayed. Both runs showed (240, 360) on tick 48, working laptop steering and launch after recovery. The second run stalled after tick 6. Used a frame-based assertion to catch the brief opening prompt after recovery. The existing Uvicorn WebSocket deprecation warning remains.
- The public Render script still used the receipt-based timer when checked. No production deploy or physical phone verification performed. Delay estimates can be inaccurate on asymmetric networks and a later stall can still interrupt play. Next is **P3.4**. Deploy the web service between rounds, reload both browsers for the new readiness protocol and repeat the [human checks](../guides/TESTING.md#human-gate) with each device creating a room.

### 2026-12-30 · P3.10 · Opening serve and notifications based on 9629e3b

- The owner requested a playable first shot and prominent notifications for room problems, departures and results. Updated `app/hockey.py`, `app/room.py`, `web/app.js`, `web/rink.js`, `web/index.html`, `web/style.css` and new `web/notice.js`. Updated tests in `tests/test_hockey.py` and `tests/browser/browser.test.js`, ADR 009, architecture, tracker, README, roadmap, testing and interview notes.
- The original idle opening scored on tick 25. Both opening and rematch assertions failed before the change. The server now allows a second of movement before the slower shot. Replayed `new_rink()` with `step(state, {})`. The opening rebound occurred on tick 58, the first goal on tick 186 and the final score was A 5–3 on tick 508. A player who moves out of the way can still concede the opening shot.
- On Windows in the virtual environment, `python -m pytest -q tests/test_hockey.py --tb=short` passed 22 cases. `python -m pytest -q --tb=short` passed 129 with four opt-in skips. With `ARENA_RUN_LIVE=1` all 133 passed. `python -m ruff check .` and `python -m ruff format --check .` passed.
- Ran `node --test tests/browser/browser.test.js` with Edge, measurement enabled and the simulated Render environment on a temporary loopback server as in P3.8. Corrected the browser test to check keyboard movement before moving the paddle away for scoring, and to dismiss the pause dialog before leaving. All 11 passed, including held inputs, opposite result screens, unavailable rooms, pause, recovery, forfeit and rematch. Inspected local Edge screenshots with synthetic states at 320×568, 360×680 and 850×510. The existing Uvicorn WebSocket deprecation warning remains.
- No hosted deploy or physical phone run was performed. Next is **P3.4** after a manual service deploy. Follow the [human checks](../guides/TESTING.md#human-gate), verify the opening return and compare the final tick and scores from both perspectives before rematching.

### 2026-12-30 · P6 scope decision based on 9629e3b

- The owner explicitly skipped the database and computer opponent to keep the project focused on two human players. P6 is deferred. Rooms and scores disappear on process restart. See [ADR 006](../adr/006-storage.md).
- Updated the tracker, handoff, roadmap, ADR 006, architecture diagram and contract, overview, README and interview notes. Checked the P6 rows, P7 prerequisite and `git diff --check`. Documentation only. No runtime, dependency or deployment changes, so no gameplay tests were rerun.
- Next is **P3.4**. Verify the [two-person playtest](../guides/TESTING.md#human-gate) on the latest build and record both screens’ final tick, score, winner and rematch.

### 2026-12-30 · P3.9 · Gameplay accuracy and synchronization based on 41a16d1

- The owner confirmed the Render deployment, reported less phone lag with occasional missed blocks and approved the gameplay accuracy proposal. PowerShell `Invoke-WebRequest` returned 200 on the hosted health and lobby routes. The three hosted JS modules matched 41a16d1 after line ending normalization. No independent public WebSocket timing sample was taken.
- Amended ADR 009, roadmap, architecture, tracker, README, testing guide and interview notes. In `app/hockey.py` the server checks relative motion for first contact, uses remaining rebound time and keeps a pinched puck clear. In `web/rink.js`, `index.html` and `style.css` the client limits preview near contact, adapts interpolation, skips misleading blends on bursts, suspends input after 250 ms and offers optional input acknowledgement time and draw rate.
- In `tests/test_hockey.py` the previous code failed two end-specific edge shots, a moving graze and remaining rebound travel. Two more cases caught center overlap during development. Idle replay still ended B 5–4 at tick 393. A TestClient shutdown race interrupted one default run after the Render assertions passed. `tests/test_render.py` now checks a repeated create is rejected and awaits the server close. On Windows in the virtual environment, `python -m pytest -q --tb=short` passed 128 with four opt-in skips. With `ARENA_RUN_LIVE=1` all 132 passed. `python -m ruff check .` and `python -m ruff format --check .` passed.
- In `tests/browser/browser.test.js` the old preview overlapped the puck center after a two-tick input delay and ignored input during a 202 ms gap. An additional four-update burst cut across a paddle before the bearing guard. Both replays now preserve separation. Ran `node --test tests/browser/browser.test.js` with Edge, `ARENA_BROWSER_MEASURE=1` and `python -m tools.bench_server <port>` on loopback with the Render environment simulated as in P3.8. All 11 passed, including phone controls, Stats, shared result and rematch. Five emulated touches took 13.1–14.2 ms to the first movement draw and 30.6–64.5 ms to the acknowledged draw. These are local browser samples. The existing Uvicorn WebSocket deprecation warning remains.
- The replays establish possible causes. Late inputs can still miss, and physical phone performance after these changes is unknown. Next is **P3.4** after a manual Render deploy between games. Follow [human checks](../guides/TESTING.md#human-gate) and record device/browser versions, common result, final tick, rematch and any observed lag with Stats enabled. Storage remains undecided.

### 2026-12-30 · P3.8 · Render preparation based on c5e3864

- The owner requested a GitHub push of the current air hockey demo and a Render walkthrough before changing mobile controls or adding a computer opponent. The published changes include the previous P3.6 and P3.7 work documented below. P3.4 remains open. The phone report lacks a final tick, result and rematch receipt.
- Added `render.yaml` for one free Singapore service with manual code deploys, Python 3.12.13, one worker, bounded WebSocket settings and a health probe. Updated `app/main.py` to use the assigned origin and hide metrics on Render. Added `tests/test_render.py`. Updated README, architecture, tracker, roadmap, testing, interview notes and ADRs 002 and 005. Local defaults are unchanged.
- Both new tests failed on the old defaults. After the change, `python -m pytest -q tests/test_render.py tests/test_main.py tests/test_metrics.py tests/test_gateway.py --tb=short` passed 15 cases on Windows. `python -m pytest -q --tb=short` passed 120 with four opt-in skips. Repeating with `ARENA_RUN_LIVE=1` passed all 124. `python -m pip check`, `python -m ruff check .` and `python -m ruff format --check .` passed.
- `node --test tests/browser/browser.test.js` passed all ten cases with Edge, measurement enabled and `python -m tools.bench_server <port>` on loopback. Simulated `RENDER=true` and the local URL as `RENDER_EXTERNAL_URL`. The pinned legacy Uvicorn WebSocket backend still emits its known deprecation warning. Parsed the Blueprint with PyYAML, checked the start flags using Click with Uvicorn startup mocked and ran PowerShell `Test-Json` against the [Render schema](https://render.com/schema/render.yaml.json). All passed.
- No Render account deployment, Linux build, public WSS connection or physical phone latency measurement was performed. The existing client still stops preview after a 150 ms gap. Next is **P3.4** using the [hosted checks](../guides/TESTING.md#hosted-playtest-checks) after the owner deploys the Blueprint.

### 2026-12-30 · P3.7 · Air hockey · local changes based on c5e3864

- The owner reported poor phone response and slow synchronization and chose air hockey with drag controls and a five-goal win condition. [Design decision](../adr/009-air-hockey.md)
- Added the deterministic 30 Hz rink in `app/hockey.py`. Updated protocol, registry, gateway and room for game-specific admission, bounded match-scoped paddle targets, full snapshots and same-room reset. The original v1 grid workload remains available for compatibility. Reworked `web/index.html`, styles, app and board. Added `web/rink.js` for drag, tap, mouse, keyboard, preview and interpolation. Updated the tracker, contract, overview, README, ADRs, roadmap, two-device guide, testing and interview notes.
- On native Windows with Python 3.12.13, `python -m pytest -q --tb=short` passed 118 with four opt-in skips. With `ARENA_RUN_LIVE=1` it passed all 122, including the new `tests/test_hockey.py`. `python -m pip check`, `python -m ruff check .`, `python -m ruff format --check .` and `git diff --check` passed.
- In `tests/browser/browser.test.js` the first phone run caught a 4 px overflow during countdown at 320×568. Reserved more vertical space. A rematch assertion sampled a fixed tick that could precede the tap. It now checks after the actual tap tick. The focused phone test then passed. With `ARENA_BROWSER_CHANNEL=msedge`, `ARENA_BROWSER_MEASURE=1` and `ARENA_BROWSER_URL` set to the loopback origin served by `python -m tools.bench_server <port>`, `node --test tests/browser/browser.test.js` passed all ten checks. Two browsers agreed on the final match and played on the same sockets again. Verified drag, portrait and landscape fit, preview before acknowledgement, stalled stream, reconnect and forfeit. Inspected the lobby and rink on mobile and desktop viewports.
- Focused input samples on loopback in ms, in trial order, from DOM event to canvas draw call. Emulated touch movement 15.8, 15.3, 12.4, 13.6, 14.7 and acknowledged draw 49.3, 31.8, 46.3, 31.0, 31.9. Keyboard movement 6.0, 4.4, 6.9, 3.2, 6.1 and acknowledged draw 22.5, 20.5, 23.7, 53.1, 39.1. The Python suite ran concurrently for part of the browser run. These samples exclude physical display time and Wi-Fi. The Phase 5 capacity matrix covers Grid Duel only.
- Next is **P3.4** with the [two-device guide](../guides/TWO_DEVICE_DEMO.md). The owner's earlier lag report concerned the previous game. No physical air hockey results yet. The laptop Wi-Fi profile was Public at the check, so testing stayed on loopback. Use a trusted private network for the two-player check. Phase 3 awaits that human receipt.

### 2026-12-30 · P3.6 · Same-room rematches · local changes based on c5e3864

- The owner reported needing a new invite after each round. The room owner now accepts one vote from each connected seat during terminal retention. A second vote starts a clean countdown with a new match UUID and the same invite, tokens and WebSocket bindings. Disconnect or replacement clears that seat's vote. The browser shows when the other player is ready and now sends turn messages scoped to the visible match. Updated `app/gateway.py`, `app/protocol.py`, `app/room.py`, `web/app.js`, `web/index.html` and `web/style.css`. The contract, roadmap, README, playtest guide, testing guide, tracker, overview and interview notes describe the revised behavior. [Rematch decision](../adr/008-rematch.md)
- Focused protocol, room, gateway, pressure and metrics suites passed 68 tests. `python -m pytest -q --tb=short` passed 105 tests with four opt-in skips. On Windows with Python 3.12.13, setting `ARENA_RUN_LIVE=1` and rerunning the same command passed all 109 tests. `python -m ruff check .`, `python -m ruff format --check .` and `git diff --check` passed. Verified 126 relative file links before the final handoff entry.
- With `ARENA_BROWSER_CHANNEL=msedge`, `ARENA_BROWSER_MEASURE=1` and `ARENA_BROWSER_URL` pointed at `python -m tools.bench_server <port>` on loopback, `node --test tests/browser/browser.test.js` passed all ten checks. The touch and keyboard pair played a second round on the same connection, kept their seats and agreed on the result. The legacy load driver still models new rooms per round. The Phase 5 load matrix was not rerun for this change.
- P3.4 still needs the physical laptop-and-phone run with two people. Phase 3 is awaiting that exit evidence and the phone and rematch changes remain local. Use the [two-device guide](../guides/TWO_DEVICE_DEMO.md) to capture the shared verdict and rematch.

### 2026-12-30 · P3.5 · Phone steering · local changes based on c5e3864

- The owner requested and authorized phone controls. Added a four-arrow pad to `web/index.html` and `web/style.css`. `web/app.js` sends the same sequenced turn for a tap or keypress and disables the pad outside active play or while the connection is down. Updated the tracker, roadmap, README, overview, architecture, two-device guide, verification guide and interview notes.
- Added `tests/browser/browser.test.js` coverage for a touch-emulated phone against a keyboard player on a live loopback server. The regression first failed because there were no touch controls. A later run found that the board extended below the 568×320 landscape viewport. The compact landscape layout now places the arrows beside the board and hides the intro during a match. The focused test passed after both fixes. It also verified 320×568 portrait layout, touch targets at least 44 CSS pixels, countdown input suppression, one acknowledged turn and a shared terminal board.
- Windows native Python 3.12.13 passed `python -m pytest -q --tb=short` with 98 passed and four opt-in skips. `ARENA_RUN_LIVE=1` with `python -m pytest -q tests/test_live.py --tb=short` passed all four live socket tests. `python -m pip check`, `python -m ruff check .` and `python -m ruff format --check .` passed. With `ARENA_BROWSER_CHANNEL=msedge`, `ARENA_BROWSER_MEASURE=1` and `ARENA_BROWSER_URL` set to a temporary loopback server running `python -m tools.bench_server <port>`, `node --test tests/browser/browser.test.js` passed all ten cases. Checked 101 relative file links in the changed Markdown files.
- Next is **P3.4**, the two-person laptop-and-phone run. The automation used emulated touch in Edge on loopback. A physical phone, peer Wi-Fi access and human play still need a receipt. [Two-device guide](../guides/TWO_DEVICE_DEMO.md)

### 2026-12-30 · Phase 5 · Measurements · based on b78014a

- P5.4 compared retained occupancy against the 100-room cap and checked server CPU, driver lag, queue pressure and step time. The report records a 70-room peak, zero overruns and server use of 9.17–9.58% of one logical core at ten pairs. Kept the current runtime and retention policy for the measured workload. Updated the README, overview, architecture, testing guide, interview notes, tracker and ADR index. [Bottleneck evaluation](../benchmarks/2026-12-30-loopback.md#room-slot-pressure)
- Phase gate on native Windows used Python 3.12.13, Node 22.13.1, Playwright 1.66.1 and Edge 159.0.4402.78. `python -m pytest -q --tb=short` passed 98 tests with four opt-in skips. With `ARENA_RUN_LIVE=1`, `python -m pytest -q -s --tb=short` passed all 102 tests. With `ARENA_BROWSER_CHANNEL=msedge` and `ARENA_BROWSER_MEASURE=1`, `npm.cmd --prefix tests/browser test` passed all nine cases against a local live-test server. `python -m pip check`, `python -m ruff check .`, `python -m ruff format --check .` and the local Markdown link check passed. The two-person LAN trial still needs human evidence.

- P5.3 ran `& ./tools/benchmark.ps1 -Output .bench/phase5-final` and generated tables with `python -m tools.summarize .bench/phase5-final`. All nine windows met the timing and agreement targets. The driver checked 3,100 complete rounds and 70,462 shared revisions. The separate `-CheckRetention` smoke run returned to zero rooms and sockets. The evidence archive passed integrity and source-blob checks. Recovery and focused Edge draw timings are documented in the [dated baseline](../benchmarks/2026-12-30-loopback.md). Next is P5.4.

- During P5.3 the first sampler read the Windows venv redirector, which showed roughly 6 MiB and negligible CPU for both programs. The runner now samples the interpreter child. The next attempt caught a normal-close race in which the writer reached Uvicorn after the reader processed disconnect. The prior one-pair trial is preserved in `.bench/phase5-baseline-v2`. The writer now stops before that send. The pressure regression in `tests/test_pressure.py` and the gateway suite passed all 11 focused checks. The baseline ran again from a fresh server after the fix.

- P5.2 added `tools/load.py` and comparator and exact-ack tests. `python -m pytest -q tests/test_load.py` passed two cases, including forced divergence. The one-pair smoke command `& ./tools/benchmark.ps1 -Tiers 1 -Seeds 42 -Warmup 3 -Duration 12 -Output .bench/smoke-verified` checked three complete pairs and 20 exact acknowledgements. The first smoke produced valid driver evidence but PowerShell lost the child exit code. Acquiring the process handle before waiting fixed that runner failure. Ruff passed. Next is P5.3.

- P5.1 added aggregate counters, histograms and credential-free lifecycle events in `app/metrics.py` and instrumented the gateway, room and registry. `/metrics` accepts loopback clients. `python -m pytest -q tests/test_metrics.py tests/test_room.py tests/test_gateway.py tests/test_pressure.py --tb=short` passed 26 cases. The earlier TestClient teardown race recurred in the Origin case. The test now observes the server close before leaving the socket context. Ruff lint passed. Next is P5.2.

### 2026-12-30 · Phase 4 · Recovery · based on 43abe70

- P4.4 added [pressure tests](../../backend/tests/integration/test_pressure.py) for blocked sends, command saturation, a malformed flood, cancelled admission and shutdown. The slow socket held one snapshot in flight and one pending while the healthy room advanced. Closed rooms, socket handlers and reader and writer tasks returned to idle. The [live tests](../../backend/tests/integration/test_live.py) verified that a silent receiver triggered transport heartbeat closure and that the room granted a fresh grace period before successful resume.
- Phase gate on Windows used Python 3.12.13, Node 22.13.1, Playwright 1.66.1 and Edge 159.0.4402.78. `python -m pytest -q` passed 92 cases with four opt-in skips. With `ARENA_RUN_LIVE=1`, `python -m pytest -q --tb=short` passed all 96 Python cases. With `ARENA_BROWSER_CHANNEL=msedge` and `ARENA_BROWSER_URL` pointing to the loopback live-test launcher, `npm.cmd --prefix tests/browser test` passed eight cases, including replacement without a retry from the old tab. `python -m pip check`, `python -m ruff check .`, `python -m ruff format --check .` and the local Markdown link check passed. The initial TestClient teardown cancellation did not recur in the phase checks or twelve focused reruns. Updated [testing](../guides/TESTING.md) and [interview notes](../INTERVIEW.md). Human LAN play and performance measurements remain unverified. Next eligible engineering task is P5.1.

- P4.3 added tab-scoped credentials, reconnect with bounded retries and visible pause, reconnect and stale-room feedback in `web/app.js`. All seven tests passed with `ARENA_BROWSER_CHANNEL=msedge` and `node --test tests/browser/browser.test.js` against the loopback live-test launcher. Edge exited inside the sandbox before any cases ran. The suite passed with local browser launch outside the sandbox. A separate Playwright check stopped Uvicorn during a live round and restarted it on the same port. Both tabs cleared their stale seats after rejection and a new room opened. Updated the setup, session contract, demo guide, overview and ADR 005. Next is P4.4, overload and cleanup.

- P4.2 added strict `resume` frames and room-owner admission for valid credentials. The fresh outbox acts as the seat generation, so delayed commands holding an old outbox cannot affect the new binding. Replacement closes the old WebSocket with 4001. New connections receive a private welcome with the consumed sequence, then a full snapshot. `python -m pytest -q tests/test_room.py tests/test_registry.py tests/test_protocol.py tests/test_gateway.py --tb=short` passed 58 cases. With `ARENA_RUN_LIVE=1`, `python -m pytest -q tests/test_live.py -k resume --tb=short` passed the loopback resume and replacement case. Ruff lint passed. Next is P4.3, browser refresh and retry.

- P4.1 added room pause, individual 10 s grace deadlines, a 30 s cumulative pause budget, expiry precedence and terminal abandonment. Updated the run commands and live harness to use 5 s WebSocket ping interval and timeout. `python -m pytest -q tests/test_room.py tests/test_gateway.py --tb=short` passed 16 cases. Ruff lint passed. The initial baseline encountered a WebSocket TestClient teardown cancellation. The focused rerun passed. Next is P4.2, wiring seat resume through admission.

### 2026-12-30 · Phase 3 · Browser demo · based on c20e9fe

- P3.4 could only be verified through a two-person run. Two people on independently focused devices were unavailable in this session. The next step is to record their steering, matching tick and verdict, and rematch using the [two-device guide](../guides/TWO_DEVICE_DEMO.md).
- Final checks on Windows used Python 3.12.13, Node 22.13.1, Playwright 1.66.1 and Edge 159.0.4402.78. `$env:ARENA_BROWSER_CHANNEL='msedge'` and `npm.cmd --prefix tests/browser test` passed all five browser cases. The final viewport check fit the entire board at 1280×720. `$env:ARENA_RUN_LIVE='1'` and `python -m pytest -q --tb=short` passed all 79 Python cases, including the live transport tests. Pip, Ruff lint and Ruff format checks passed. Updated README, overview, architecture, verification and interview notes to describe the browser and separate human evidence.

- P3.3 added the [two-device guide](../guides/TWO_DEVICE_DEMO.md) with exact Origin configuration, a narrowly scoped Windows firewall rule and teardown. Two independent Edge contexts on the same Windows host loaded the page and connected over loopback. Leaving an active match awarded the remaining seat a forfeit. The remaining player then created a fresh room at tick zero. The clipboard fallback also selected the invite for manual copying. LAN reachability and firewall changes were not exercised.

- P3.2 added the board renderer, countdown and keyboard input to `web/` and extended the [browser tests](../../frontend/tests/browser/browser.test.js). Four cases passed. Both browsers steered with different key sets and drew the same terminal board. A viewport at 390 px had no horizontal overflow. A mocked socket verified increasing sequences, ignored key repeats, stale and foreign snapshots, and kept the board fixed through 400 ms without a new snapshot. The server still decides the winner and the browser stores no resume credential until Phase 4.

- The owner authorized Phase 3. P3.1 added the static lobby in `web/`, same-origin routes in `app/main.py`, and route coverage in `tests/test_main.py`. Three route tests passed. Two headless Edge tests verified creation, clipboard copy, join from a separate context, third-player refusal, invalid codes and recovery from an unavailable invite. The optional Node test runner and locked Playwright dependency live under `tests/browser/`. The Python runtime gained no dependencies.

### 2026-12-30 · Phase 2 · Networked rooms · Windows Python 3.12.13 · based on 6e96b18

- P2.5 added [live tests](../../backend/tests/integration/test_live.py). With `$env:ARENA_RUN_LIVE='1'`, `python -m pytest -q tests/test_live.py --tb=short` passed both tests on Windows using temporary one-worker Uvicorn processes on loopback. Both matches consumed both submitted turns, agreed on overlapping revisions and ended with opposite winners. Rejoining during retention returned `full`. After expiry the sockets closed and both invites returned `unavailable`. A missing Origin yielded HTTP 403 and a fragmented oversized message closed with 1009. Shutdown with a waiting room closed the socket with 1012 and cleared the room registry, tasks and connection count.
- The sandbox blocked loopback in the first run, so the live suite ran with loopback access. The first run with access revealed a race in the test harness. The harness now reports its port after Uvicorn starts listening. The default test suite uses no network and skips the two opt-in cases.
- Updated README, overview, architecture, verification, interview notes, tracker and ADRs 003–005 to document the delivery. Declared Pydantic as a direct dependency in `pyproject.toml` using the existing pin. `python -m pip check` reported no broken requirements. `python -m pytest -q` passed 76 cases with 2 opt-in skips. Ruff lint and format checks passed. Verified 109 local Markdown links and anchors. Test evidence is limited to native Windows loopback and automated clients.

- P2.4 added `app/gateway.py`, mounted `/ws` through the FastAPI lifespan and documented the launch settings in README. [Gateway tests](../../backend/tests/integration/test_gateway.py) passed all seven cases for Origin, private welcome, rejection, handshake capacity, timeout and rate limits. Ruff lint and formatting passed. The pinned legacy Uvicorn WebSocket backend exposes both transport bounds specified in the plan. Uvicorn marks this backend deprecated. Recheck buffer controls when upgrading. [Uvicorn settings](https://uvicorn.dev/settings/#implementation)

- P2.3 added `app/registry.py` and [registry tests](../../backend/tests/unit/test_registry.py). Invitations and seat credentials use separate random values, and room retirement removes only its own entry. Four focused tests passed, including a two-join race, cancelled admission, code collision, capacity and expiry. Ruff lint and formatting passed.

- P2.2 added `app/room.py` and [room tests](../../backend/tests/unit/test_room.py). The owner enforces monotonic deadlines, supersedes pending turns by sequence, publishes immutable snapshots and handles forfeits and retention. Six focused tests passed, including expiration at a boundary, one step after a clock stall and reliable disconnect with a full queue. Ruff lint and formatting passed.

- P2.1 added strict v1 client frames and compact public and private serializers in `app/protocol.py`, with [protocol tests](../../backend/tests/unit/test_protocol.py). The focused suite passed 29 cases. Ruff lint passed and the two files were formatted. The initial Phase 1 suite also passed all 30 cases before the change.

### 2026-12-30 · Phase 1 · Windows Python 3.12.13, based on 8fd2d03

- P1.3 added seeded replays, swapped seats, entry into a departing head's cell and the two 200-tick fixtures to `tests/test_game.py`. The safe route filled 402 cells and drew. Turning A north on move 200 filled 401 cells and awarded B a collision win. Checked every tick for in-bounds occupancy. The focused suite passed all 28 cases.
- Added replay instructions in README and updated the overview, architecture, testing plan, interview journal and tracker. Ran both README examples in Python and observed the draw on 28 and B winning on 7. Verified local Markdown links. `python -m pytest -q` passed all 30 tests. `python -m ruff check .` and `python -m ruff format --check .` passed. No networked match, human trial or benchmark was run.

- P1.2 added `step` and reversal handling in `app/game.py` and movement, collision, invalid input and terminal tests in `tests/test_game.py`. `python -m pytest -q tests/test_game.py` passed 22 cases including the no-input draw on tick 28. `python -m ruff check app tests` and `python -m ruff format --check app tests` passed.

- P1.1 added frozen players, state and outcomes, direction vectors, initial occupancy and bounds in `app/game.py`. `python -m pytest -q tests/test_game.py` passed 10 cases covering initialization, independence, corners and edges.

- Confirmed a clean branch and reran `python -m pip check`, `python -m pytest -q` (2 passed), `python -m ruff check .` and `python -m ruff format --check .` in `.venv`. Marked ADR 001 and the ADR index for the adopted rules.

### 2026-12-30 · Phase 0 GitHub setup

The owner requested a GitHub update after each completed phase. Initialized Git on main, connected the empty public [ArenaNet repository](https://github.com/LakshayRathore18/ArenaNet) as origin, replaced the README clone placeholder and recorded the workflow in AGENTS.md. Use Git history for phase commit IDs. Verify each push against the remote branch.

### 2026-12-30 · P0.3 · local workspace

- Added setup and troubleshooting to [README](../../README.md#run-locally), linked the health checks from [testing](../guides/TESTING.md), and documented ASGI lifespan and process isolation in the [interview journal](../INTERVIEW.md#engineering-journal). Updated [TODO](../../TODO.md) after verification.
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
