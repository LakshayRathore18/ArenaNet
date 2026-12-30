# Session handoff

**Current checkpoint · Networked rooms and live loopback verification**

- The owner authorized Phase 2 on 2026-12-30. [ADRs 003–005](adr/README.md) cover the wire protocol, room ownership and invite admissions. Reconnect and elective storage remain future work.
- Two concurrent Grid Duel matches produced consistent snapshots and distinct results on a real one-worker Uvicorn server. See [verification](#implementation-evidence) for commands and results. Human play and benchmarks are future milestones.
- The Windows `.venv` is ready. The live test servers have stopped. Use the [startup instructions](../README.md#run-locally). Recreate the venv with Python 3.12 if the original interpreter moves.
- When authorized, start **P3.1** in the [roadmap](ROADMAP.md). Read the [wire contract](../ARCHITECTURE.md#wire-contract), then build the lobby using create and join over `/ws`. Serve the page and socket from the same origin. P3.4 requires two humans.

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
