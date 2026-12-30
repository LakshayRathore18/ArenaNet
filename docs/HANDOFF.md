# Session handoff

**Current checkpoint · Deterministic Grid Duel rules and local health check**

- On 2026-12-30 the owner authorized Phase 0 and requested documentation for every change. [ADR 002](adr/002-runtime.md) covers the adopted runtime. Elective storage remains undecided. The [tracker](../TODO.md) owns task state.
- The original workspace was empty and had no Git metadata. The planning pass added Markdown only.
- The source review covers all five suggested repositories at linked commits. It used static inspection. No third-party project was executed. Phase 1 now exercises the planned 200-step route in Python.
- The Windows `.venv` is ready. The server is stopped. Use the [startup instructions](../README.md#run-locally). The venv depends on the existing Python 3.12 installation. If that interpreter moves, recreate the venv with another Python 3.12 installation.
- On 2026-12-30 the owner authorized Phase 1. [ADR 001](adr/001-game.md) covers the game rules. No WebSocket or UI work is in scope.
- When authorized, start **P2.1** in the [roadmap](ROADMAP.md). Read the [wire contract](../ARCHITECTURE.md#wire-contract) and ADR 003 before adding protocol models. Use the frozen game state for snapshots. The room must supply membership, connection status and sequence acknowledgements separately.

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
