# ArenaNet

**Air Hockey** is a two-player browser game. Defend the bottom goal with a finger, mouse or keyboard. The first to five goals wins. The server decides collisions and scores and sends both screens the same state. The two-person LAN playtest is pending. [Progress tracker](TODO.md)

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

Open the [Air Hockey lobby](http://127.0.0.1:8000/) or check [server readiness](http://127.0.0.1:8000/healthz). The health endpoint returns HTTP 200 and `{"status":"ok"}` while the server is ready. Press Ctrl+C in the server shell to stop.

The WebSocket endpoint at `/ws` accepts Origin `http://127.0.0.1:8000` by default. If you change ports, use the same port for the probe and add the exact page origin to `ARENA_ALLOWED_ORIGINS` before starting the server. The variable accepts a comma-separated list. The launch command selects the Uvicorn backend that enforces both the 512-byte message limit and the 16-message receive queue. [Uvicorn settings](https://uvicorn.dev/settings/#implementation)

If imports fail, check that `python -m pip --version` points inside your environment, rerun the pinned install and try `python -c "import uvicorn, websockets"`. The direct dependencies live in `pyproject.toml`. When changing them, refresh the pins in `requirements.txt`, preserve the platform markers and verify a fresh install.

## Deploy a Render playtest

1. [Deploy ArenaNet to Render](https://render.com/deploy?repo=https://github.com/LakshayRathore18/ArenaNet) and sign in. Alternatively open [Render Dashboard](https://dashboard.render.com/), select **New → Blueprint** and connect `LakshayRathore18/ArenaNet`.
2. If prompted, name the Blueprint `arenanet`, select `main` and keep the path `render.yaml`. Check that the preview creates **one new Free web service in Singapore**. The [Blueprint](render.yaml) supplies Python 3.12, build and start commands, one worker, and the health check. No secrets or database are needed.
3. Select **Deploy Blueprint**. Open the service when it is live. Use the HTTPS address Render assigns. Append `/healthz` to check for `{"status":"ok"}`. The app takes the allowed browser origin from [RENDER_EXTERNAL_URL](https://render.com/docs/environment-variables). Leave `ARENA_ALLOWED_ORIGINS` unset for this URL.
4. Open the same HTTPS address on both devices. Create a room, share its code privately, join, steer and compare final scores and tick. Try a rematch. This checks the secure WebSocket path as well as page loading. If the lobby loads but creation fails, check the address and Origin settings.

Anyone can reach the service and create a room. Use it for a small playtest with trusted guests. Hosted metrics are disabled. [Free services](https://render.com/docs/free) can take about a minute to wake after 15 minutes of inactivity. Restarts and redeploys erase rooms. Automatic code deploys are off to avoid interrupting matches. For later code changes use **Manual Deploy → Deploy latest commit** between games. [Render Blueprint guide](https://render.com/docs/infrastructure-as-code)

## Play in the browser

1. Open the [local lobby](http://127.0.0.1:8000/) in two browser contexts. Select **Create room** in the first and **Join room** with the invite code in the second.
2. Keep both screens open while **Syncing players** appears. The countdown starts automatically. Drag on your half of the rink or use arrows / WASD. Each player defends the bottom goal. Hold a control through the countdown to move as play starts. The puck waits at least one second and until both screens confirm live updates. Staying centered returns the first serve. If the start times out, both players can choose **Rematch**.
3. Refresh the same tab during countdown or play to recover your seat. When the server detects a disconnect, play pauses and the seat has up to 10 seconds to return. If the grace period expires with one player connected, that player wins by forfeit.
4. The result pop-up shows your score first and the final tick. Both players can select **Rematch** within 30 seconds to start another round. If you dismiss the pop-up, select **View result** to reopen it. Select **Leave room** to return to the lobby and clear that tab's saved seat.

For a lag check, turn on **Stats** and move your paddle. **Input** shows the last time in milliseconds from sending a target to receiving its server acknowledgement, including the wait for a game tick. **FPS** counts rink draws per second. The paddle preview follows the server more closely near the puck, so a late swipe can still miss.

To play across two devices, such as a laptop and a phone, use the [two-device guide](docs/TWO_DEVICE_DEMO.md).

## Try a networked match

The original Grid Duel integration tests start their own one-worker Uvicorn process on a free loopback port. They start two matches, steer both seats, compare the shared snapshots and wait for the 30-second retention period. They also verify recovery, transport rejection and server shutdown. Run them from the project root with the virtual environment active.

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

The original Grid Duel workload met both latency targets at ten pairs in three trials. See the workload, thresholds and per-trial results. [Measurement contract](docs/TESTING.md#p5-measurement-contract) · [Loopback baseline](docs/benchmarks/2026-12-30-loopback.md)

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

With the virtual environment active, run `python -m pytest -q tests/test_hockey.py` or try this from the project root.

```python
from app.hockey import new_rink, step

state = new_rink()
while state.outcome is None:
    state = step(state, {})

print(state.tick, state.a.score, state.b.score, state.outcome)
```

With idle paddles, A wins 5–3 on tick 508. To move A during the opening hold, try `step(new_rink(), {"A": (290, 620)})`. [Rules](ARCHITECTURE.md#deterministic-rules)

## Project plan

| Decision | Recommendation |
|---|---|
| What to build | A two-player browser game with invite codes and rematches in the same room |
| Where to start | Python 3.12, FastAPI, one Uvicorn worker, WebSockets, plain JavaScript and Canvas |
| Where to stop | Deliver real play first. Add reconnect, failure testing and a repeatable local benchmark before interviews. |
| What can wait | Optional PostgreSQL results, then only evidence-driven changes. No mandatory hosting, C++ service, Redis, broker or GPU. |
| Main limit | A restart ends active rooms. Recovery covers a dropped connection while the server remains alive. |

1. Read the [short walkthrough and scope](PROJECT_OVERVIEW.md).
2. Inspect the [source reviews](docs/RESEARCH.md), [system diagrams and protocol](ARCHITECTURE.md) and [decision records](docs/adr/README.md).
3. Review the [phase plan](docs/ROADMAP.md) beside the [task tracker](TODO.md). P3 is the first two-human milestone. P7 is the interview-ready release.
4. Check the [test and benchmark plan](docs/TESTING.md) and [interview rehearsal](docs/INTERVIEW.md).

## Continue with another model

[Agent instructions](AGENTS.md) · [Current handoff](docs/HANDOFF.md) · [Task status](TODO.md)

Give the next model a phase or task ID. Have it read the handoff, verify the prerequisites, document each change and update the tracker before stopping.
