# ArenaNet

**Real-time air hockey for two players.** Open a room, send a friend the invite code and race to five goals. Play across a phone and a laptop using the same link.

**[Play ArenaNet on Render ↗](https://arenanet.onrender.com/)** · [How it works](docs/architecture/README.md) · [Run locally](#run-locally) · [Documentation](docs/README.md)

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

![Player A and player B send paddle targets to one Python room, which moves the puck, checks hits and returns the board to both browsers](docs/assets/room-flow.svg)

The browser sends **where you want the paddle to go**. One Python task per room applies both players’ targets, moves the puck and decides goals. A tick is one step of this calculation. The room aims for 30 ticks per second.

- **Fast controls.** The browser previews your paddle immediately. It blends recent updates to animate the puck and opponent.
- **Shared start.** Both screens confirm they can draw the rink. The server keeps the opening puck centered until both browsers receive live updates.
- **Recovery.** Each update describes the entire rink. After a brief disconnect, the same tab can reclaim its seat and redraw the current state.

FastAPI serves the HTML, CSS and JavaScript. WebSockets carry moves and updates. Canvas draws the rink. One Uvicorn worker keeps all rooms in memory, so a restart or redeploy ends active games. No accounts, database or frontend build are required.

[Follow one shot through the code](docs/architecture/README.md) · [Message formats and timing](docs/architecture/REFERENCE.md#wire-contract)

## Run locally

Use **Python 3.12** and Git. Start in a fresh terminal.

```sh
git clone https://github.com/LakshayRathore18/ArenaNet.git
cd ArenaNet
```

**Windows PowerShell** · Check that `python --version` reports 3.12 before creating the environment.

```powershell
python -m venv .venv
$env:Path = "$PWD\.venv\Scripts;$env:Path"
python -m pip install -r requirements.txt
```

**Linux, macOS or WSL** · Use a separate virtual environment for each operating system.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

**Start the server** in the same terminal.

```sh
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --ws websockets --ws-max-size 512 --ws-max-queue 16 --ws-ping-interval 5 --ws-ping-timeout 5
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

The default suite skips the optional live socket tests. The [developer guide](docs/guides/DEVELOPMENT.md) covers those tests, browser playtests and offline physics replay. The [recorded load test](docs/benchmarks/2026-12-30-loopback.md) used the earlier Grid Duel workload on one machine. Hosted air hockey capacity remains unmeasured.

## Repository guide

| Path | What lives here |
| --- | --- |
| [app/](app/) | Python server, WebSocket handling, room ownership and game rules |
| [web/](web/) | Lobby, input, canvas rendering and result dialogs |
| [tests/](tests/) | [Unit](tests/unit/), [integration](tests/integration/) and [browser](tests/browser/) checks |
| [tools/](tools/) | Local load generator, benchmark server and result summaries |
| [docs/](docs/README.md) | Architecture, setup guides, decisions and verification history |
| [render.yaml](render.yaml) | Single-worker Render deployment |

[Design decisions](docs/adr/README.md) · [Testing guide](docs/TESTING.md) · [Project tracker](TODO.md)
