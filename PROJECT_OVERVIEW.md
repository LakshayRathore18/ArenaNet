# ArenaNet | Project overview

Two browsers can create, join and play a full match through the local server. The page renders complete snapshots from the WebSocket connection and can recover its seat after a refresh during play. A match also runs directly in Python for rules testing. The server passed the local ten-pair workload across three trials. The two-person LAN playtest is pending. [Play instructions](README.md#play-in-the-browser) · [Loopback baseline](docs/benchmarks/2026-12-30-loopback.md) · [Task tracker](TODO.md)

## What you will show

Open the application on two laptops. One person creates a private Grid Duel room and reads out the invite code. The other joins. After a countdown each player steers a moving marker, leaving a permanent trail. Stay alive longer than your opponent. If both enter the same empty square, both crash and the game ends in a draw.

Each browser can see a different instant of the match. One server takes both turns, checks both moves against the same board, and sends one verdict to both screens. A second room can be playing independently. Refresh one screen mid-round to demonstrate recovery.

FocusTube and Devanagari Multi-OCR already demonstrate application and ML work. ArenaNet gives you a concrete way to discuss ordering, timing, network failures and capacity under load. Every visible feature should make one of these engineering questions easier to explore.

## Why this game

| Candidate | Engineering value | Cost or limitation |
| --- | --- | --- |
| Turn-based board game | Clear validation and session handling | Little pressure on timing or continuous synchronization |
| Paddle rally | Real-time movement with a tiny state | Fast ball collisions and smoothing can dominate the demo |
| Top-down shooter | Rich latency and fairness questions | Aiming, hit detection, prediction and artwork expand scope |
| Grid Duel | Simultaneous moves, fixed deadlines and visible disagreements | Coarse motion, growing snapshots and an unforgiving first round |

A small finite board makes the cost of sending the whole state easy to measure. The game needs two colors, distinct head shapes and keyboard controls. There is no physics engine, AI opponent, asset pipeline or GPU requirement.

## Follow one turn

1. Browser A sends a direction and sequence number over its open WebSocket. The server knows the seat from the connection.
2. The room keeps the latest valid turn for each player. Every 100 ms of active play it computes both moves together. A late message waits for the next available step.
3. The server sends a complete board with a tick number and the sequence numbers consumed. If a slow screen misses an intermediate picture, the next picture still makes sense.
4. Both browsers draw the board. The server alone ends the round. If enabled, PostgreSQL stores a short result after play.

FastAPI serves the page and accepts connections. Uvicorn runs one Python process. Asyncio lets rooms take turns on one event loop while sockets wait for data. The benchmark tracks timing as the number of rooms rises. At the highest tested tier, peak occupancy reached 70 of 100 room slots and the simulation step p99 stayed in the at-most-1 ms bucket. [Loopback baseline](docs/benchmarks/2026-12-30-loopback.md)

## Scope and stopping points

| Priority | What counts |
| --- | --- |
| Essential playable milestone, P0–P3 | Free local setup, two real humans, private guest seats, legal turns, shared outcome, multiple isolated rooms, basic input limits, disconnect ends play cleanly |
| Advanced portfolio work, P4–P5 | Timed reconnect, slow-client handling, failure tests, operational metrics and a reproducible capacity baseline. Plan to finish these before interviewing. |
| Elective advanced work, P6 | Durable match summaries and idempotent writes if time permits. The demo runs with storage disabled. |
| Essential handoff, P7 | Rehearsed human demo, reproducible instructions, test evidence, measured limitations and interview notes |
| Stretch only | FIFO pairing if codes become inconvenient, persistent identities if history needs owners, efficient encoding or multiple hosts if measurements justify them |

A guest token proves possession of a seat only. Anyone with the invite can claim the open second seat. A process restart loses live games. Keep the initial demo on a trusted machine. Use two independently focused devices on a trusted test network for the human test. Two automated clients prove protocol behavior separately.

Read the [research](docs/RESEARCH.md), [design](ARCHITECTURE.md), [decision records](docs/adr/README.md) and [roadmap](docs/ROADMAP.md) for the reasoning behind the plan.
