# ArenaNet

Grid Duel is playable in a browser. Create or join a room, steer with the keyboard and refresh to recover your seat in an active round. The two-person LAN playtest is pending. [Progress tracker](TODO.md)

ArenaNet is a backend portfolio project for two real players. In **Grid Duel**, players steer moving markers that leave trails. A server decides each move and sends both players the same board. The most instructive moment is a tie. Two players can enter the same square in the same step, and the server has to choose a result without favoring whichever browser sent first.

## Run locally

Start in the project root, the folder containing `pyproject.toml`. For a fresh copy, use `git clone https://github.com/LakshayRathore18/ArenaNet.git ArenaNet`, then `cd ArenaNet`. If you already have the folder, skip cloning. You need Python 3.12 with venv and pip. Installation needs package access. The server runs offline.

**Windows PowerShell** (tested). Use a fresh shell for these commands. If `python --version` is outside 3.12, use the full path to a 3.12 interpreter for the first command, for example `& "C:\path\to\python.exe" -m venv .venv`.

```powershell
python -m venv .venv
$env:Path = "$PWD\.venv\Scripts;$env:Path"
python -c "import sys; print(sys.version, sys.executable)"
python -m pip install -r requirements.txt
```

**WSL2 Ubuntu** (untested). Use a separate Linux environment. A Windows virtual environment cannot be reused in WSL.

```bash
python3.12 -m venv .venv-wsl
source .venv-wsl/bin/activate
python -m pip install -r requirements.txt
```

On later visits, repeat just the PowerShell PATH line or the WSL activation line. Run these checks and start one local worker in that shell.

```text
python -m pip check
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --ws websockets --ws-max-size 512 --ws-max-queue 16 --ws-ping-interval 5 --ws-ping-timeout 5
```

Open the [Grid Duel lobby](http://127.0.0.1:8000/) or check [server readiness](http://127.0.0.1:8000/healthz). The health endpoint returns HTTP 200 and `{"status":"ok"}` while the server is ready. Press Ctrl+C in the server shell to stop.

The WebSocket endpoint at `/ws` accepts Origin `http://127.0.0.1:8000` by default. If you change ports, use the same port for the probe and add the exact page origin to `ARENA_ALLOWED_ORIGINS` before starting the server. The variable accepts a comma-separated list. The launch command selects the Uvicorn backend that enforces both the 512-byte message limit and the 16-message receive queue. [Uvicorn settings](https://uvicorn.dev/settings/#implementation)

If imports fail, check that `python -m pip --version` points inside your environment, rerun the pinned install and try `python -c "import uvicorn, websockets"`. The direct dependencies live in `pyproject.toml`. When changing them, refresh the pins in `requirements.txt`, preserve the platform markers and verify a fresh install.

## Play in the browser

1. Open the [local lobby](http://127.0.0.1:8000/) in two browser contexts. Select **Create room** in the first and **Join room** with the invite code in the second.
2. After the countdown, steer with the arrow keys or W, A, S, D. Both players should see the same final tick and outcome.
3. Refresh the same tab during countdown or play to recover your seat. When the server detects a disconnect, play pauses and the seat has up to 10 seconds to return. If the grace period expires with one player connected, that player wins by forfeit.
4. Select **Leave room** or **New game** to return to the lobby and clear that tab's saved seat.

For two people on separate devices with their own keyboards, use the [two-device guide](docs/TWO_DEVICE_DEMO.md).

## Try a networked match

The integration tests start their own one-worker Uvicorn process on a free loopback port. They start two matches, steer both seats, compare the shared snapshots and wait for the 30-second retention period. They also verify recovery, transport rejection and server shutdown. Run them from the project root with the virtual environment active.

**PowerShell**

```powershell
$env:ARENA_RUN_LIVE = '1'
python -m pytest -q tests/test_live.py
Remove-Item Env:ARENA_RUN_LIVE
```

**WSL or Linux**

```bash
ARENA_RUN_LIVE=1 python -m pytest -q tests/test_live.py
```

The default test command skips these loopback tests. For custom clients, use the [v1 wire examples](ARCHITECTURE.md#example-messages-for-tests).

## Measure local performance

The server exposes aggregate counters and timing buckets. Run the following command from the project root against a running server with the virtual environment active. [Local metrics](http://127.0.0.1:8000/metrics)

```text
python tools/load.py --url ws://127.0.0.1:8000/ws --pairs 1 --warmup 30 --duration 300 --seed 42
```

On native Windows, the benchmark runner starts and stops its own servers on loopback port 8765. The default matrix runs nine trials and takes about 50 minutes. Results go in `.bench`, which Git ignores.

```powershell
& ./tools/benchmark.ps1 -Output .bench/phase5-baseline
python -m tools.summarize .bench/phase5-baseline
```

The baseline met both latency targets at ten pairs in three trials. See the workload, thresholds and per-trial results. [Measurement contract](docs/TESTING.md#p5-measurement-contract) · [Loopback baseline](docs/benchmarks/2026-12-30-loopback.md)

## Run the browser tests

The app runs with Python alone. The optional browser tests use Node.js 20 or newer and exercise the live server with independent browser contexts. Start ArenaNet with the local command above, then run these commands in another PowerShell shell to use installed Microsoft Edge.

```powershell
npm.cmd ci --prefix tests/browser
$env:ARENA_BROWSER_CHANNEL = 'msedge'
npm.cmd --prefix tests/browser test
Remove-Item Env:ARENA_BROWSER_CHANNEL
```

Set `ARENA_BROWSER_URL` if the server is on a different origin. With `ARENA_BROWSER_CHANNEL` unset, Playwright uses its installed Chromium browser. [Playwright browser setup](https://playwright.dev/docs/browsers)

## Replay a round without a server

With the virtual environment active, run `python -m pytest -q tests/test_game.py` or try this in a Python shell from the project root.

```python
from app.game import new_game, step

state = new_game()
while state.outcome is None:
    state = step(state, {})

print(state.tick, state.outcome)
```

Both players continue straight and hit opposite walls on tick 28. The result is `28 Outcome(winner=None, reason='collision')`. To see B win on tick 7, change the initial line to `state = step(new_game(), {"A": "N"})`. Each call advances one tick without waiting for a clock. See the [rules](ARCHITECTURE.md#deterministic-rules) and [tests](tests/test_game.py).

## Project plan

| Decision | Recommendation |
|---|---|
| What to build | A two-player browser game with invite codes and one short round per room |
| Where to start | Python 3.12, FastAPI, one Uvicorn worker, WebSockets, plain JavaScript and Canvas |
| Where to stop | Deliver real play first. Add reconnect, failure testing and a repeatable local benchmark before interviews. |
| What can wait | Optional PostgreSQL results, then only evidence-driven changes. No mandatory hosting, C++ service, Redis, broker or GPU. |
| Main limit | A restart ends active rooms. Recovery covers a dropped connection while the server remains alive. |

1. Read the [short walkthrough and scope](PROJECT_OVERVIEW.md).
2. Inspect the [five source reviews](docs/RESEARCH.md), [system diagrams and protocol](ARCHITECTURE.md) and [seven decision records](docs/adr/README.md).
3. Review the [phase plan](docs/ROADMAP.md) beside the [task tracker](TODO.md). P3 is the first two-human milestone. P7 is the interview-ready release.
4. Check the [test and benchmark plan](docs/TESTING.md) and [interview rehearsal](docs/INTERVIEW.md).

## Continue with another model

[Agent instructions](AGENTS.md) · [Current handoff](docs/HANDOFF.md) · [Task status](TODO.md)

Give the next model a phase or task ID. Have it read the handoff, verify the prerequisites, document each change and update the tracker before stopping.
