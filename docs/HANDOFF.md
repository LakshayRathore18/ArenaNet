# Session handoff

**Current checkpoint · Verified local FastAPI server**

- On 2026-12-30 the owner authorized Phase 0 and requested documentation for every change. [ADR 002](adr/002-runtime.md) covers the adopted runtime. Later phases and elective storage remain open. The [tracker](../TODO.md) owns task state.
- The original workspace was empty and had no Git metadata. The planning pass added Markdown only.
- The source review covers all five suggested repositories at linked commits. It used static inspection. No third-party project was executed. An independent coordinate walkthrough checked the 200-step test route. It is a planned fixture, not evidence of implemented gameplay.
- The Windows `.venv` is ready. The server is stopped. Use the [startup instructions](../README.md#run-locally). The venv depends on the existing Python 3.12 installation. If that interpreter moves, recreate the venv with another Python 3.12 installation.
- When authorized, start **P1.1** in the [roadmap](ROADMAP.md). Rerun the P0 checks and read [deterministic rules](../ARCHITECTURE.md#deterministic-rules) and [ADR 001](adr/001-game.md) before creating `app/game.py`. No game logic, sockets or browser UI exist yet.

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
