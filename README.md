# ArenaNet

**Real-time air hockey for two players.** Open a room, send a friend the invite code and race to five goals. Play across a phone and a laptop using the same link.

**[Play ArenaNet on Render ↗](https://arenanet.onrender.com/)** · [Project walkthrough](docs/README.md) · [Interview Q&A](docs/INTERVIEW.md) · [Run locally](#run-locally)

[![ArenaNet lobby with the air hockey rink, Create room button and invite code field](docs/assets/lobby.png)](https://arenanet.onrender.com/)

## Play in the browser

1. **Create a room.** Open the [live game](https://arenanet.onrender.com/), select **Create room** and share the eight-character code privately.
2. **Join from a second device.** Enter the code and select **Join room**. Keep both screens open while the game checks the connections and counts down.
3. **Defend the bottom goal.** Drag with a finger or mouse, or use the arrow keys or WASD. You can hold a control through the countdown. The first player to five goals wins.
4. **Play again.** Both players can select **Rematch** within 30 seconds. The same room starts a fresh game at 0–0.

The first visit may take a moment if the hosted service is asleep. If you disconnect during play, reopen the same tab quickly. Once the server detects the disconnect, you have up to 10 seconds to return.

### One match, two views

<p align="center">
  <img src="docs/assets/match.png" width="75%" alt="Desktop view at tick 41 with player A defending the cyan goal">
  <img src="docs/assets/phone.png" width="21%" alt="Mobile view of the same match with player B defending the coral goal">
</p>

Both screens show **tick 41** of the same live session. Find the white puck near the center line. Player B sees the rink rotated 180°, so each player can reach their paddle at the bottom. These screenshots came from two automated browser sessions on Render, including a phone-sized viewport.

## How it works

Each browser sends paddle targets over a WebSocket. One Python task per room moves both paddles, calculates the puck's path and sends the current rink back to both players. The browser previews local movement so steering feels responsive.

React renders the lobby, scores and dialogs. A canvas animation loop draws the rink and handles fast input. FastAPI serves the Vite build and the game's WebSocket from the same address.

[Follow the match from invite to rematch](docs/README.md) · [Learn WebSockets from scratch](docs/WEBSOCKETS.md) · [Practice explaining the design](docs/INTERVIEW.md)

## How much load did one worker handle?

**50 simulated WebSocket clients across 25 connected rooms** held for three five-minute trials on an i5-12450HX. The 30 Hz hockey server acknowledged paddle inputs in **48.62–49.23 ms at p95**. In each trial, 99.46–99.65% of sent targets received an exact acknowledgement within one second. The two views agreed across 707,723 shared revisions including warmup and drain.

![Nine hockey trials at 1, 10 and 25 pairs. All held the requested connections and stayed below 50 ms at p95.](docs/assets/hockey-latency.svg)

These are local loopback measurements from 2027-01-02. The 25-pair trials averaged about 22 rooms in play because rematches include a countdown. Hosted capacity and the maximum load remain unknown.

[Per-trial results and commands](docs/benchmarks/2027-01-02-hockey.md) · [Blocked writer test](backend/tests/integration/test_pressure.py) · [Two-minute walkthrough](docs/INTERVIEW.md#two-minute-backend-demo)

## Run locally

Use **Python 3.12**, **Node.js 22.12 or newer in the 22.x series**, and Git. Start in a fresh terminal.

```sh
git clone https://github.com/LakshayRathore18/ArenaNet.git
cd ArenaNet
```

**Windows PowerShell** · Check that `python --version` reports 3.12 before creating the environment.

```powershell
python -m venv .venv
$env:Path = "$PWD\.venv\Scripts;$env:Path"
python -m pip install -r backend/requirements.txt
npm.cmd ci --prefix frontend
npm.cmd --prefix frontend run build
```

**Linux, macOS or WSL** · Use a separate virtual environment for each operating system.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
npm ci --prefix frontend
npm --prefix frontend run build
```

**Start the server** in the same terminal.

```sh
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --workers 1 --ws websockets --ws-max-size 512 --ws-max-queue 16 --ws-ping-interval 5 --ws-ping-timeout 5
```

Open [127.0.0.1:8000](http://127.0.0.1:8000/) in two separate browser windows. Use that exact address so the WebSocket origin matches. Check [server health](http://127.0.0.1:8000/healthz) if the page fails to load. Press Ctrl+C to stop.

[Use a phone on your local network](docs/guides/TWO_DEVICE_DEMO.md) · [Deploy to Render](docs/guides/RENDER.md)

## Verify the build

Run these commands from the repository root with the virtual environment active.

```sh
python -m pip check
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
```

[GitHub Actions](.github/workflows/verify.yml) builds the client, runs the default checks and exercises the loopback sockets separately. The default suite skips the optional live socket tests. The [developer guide](docs/guides/DEVELOPMENT.md) covers those tests, browser playtests and offline physics replay. The [recorded load test](docs/benchmarks/2026-12-30-loopback.md) used the earlier Grid Duel workload on one machine. Hosted air hockey capacity remains unmeasured.

## Repository guide

The [frontend](frontend/) and [backend](backend/) each own their dependencies and tests. Run the setup commands above from the repository root. FastAPI serves the built client and the WebSocket from one address.

```text
ArenaNet/
├── backend/
│   ├── app/             FastAPI, WebSockets, rooms and game rules
│   ├── tests/           Unit and integration tests
│   ├── tools/           Load driver, benchmark runner and reports
│   ├── pyproject.toml
│   └── requirements.txt
├── frontend/
│   ├── src/             React screens, styles and browser session
│   │   └── game/        Rink input and canvas rendering
│   ├── tests/browser/   Playwright scenarios
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── docs/                Walkthrough, guides and engineering decisions
├── pytest.ini           Test discovery from the repository root
└── render.yaml          Build and start commands for one web service
```

To follow a paddle movement, start with [browser input](frontend/src/game/rink.js), then open the [session](frontend/src/session.js), [WebSocket gateway](backend/app/gateway.py), [room](backend/app/room.py) and [physics](backend/app/hockey.py).

[Design decisions](docs/adr/README.md) · [Testing guide](docs/guides/TESTING.md) · [Project tracker](TODO.md)
