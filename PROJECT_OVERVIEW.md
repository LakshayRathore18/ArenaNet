# ArenaNet | Project overview

Two browsers can create, join and play a full match through the local server. The page renders complete snapshots from the WebSocket connection and can recover its seat after a refresh during play. A match also runs directly in Python for rules testing. The original Grid Duel server passed the local ten-pair workload across three trials. The two-person LAN playtest is pending. [Play instructions](README.md#play-in-the-browser) · [Loopback baseline](docs/benchmarks/2026-12-30-loopback.md) · [Task tracker](TODO.md)

## What you will show

Open the application on two devices, such as a laptop and a phone. One person creates a private Air Hockey room and shares the invite code. The other joins. Drag a paddle or use the keyboard to defend the near goal. First to five wins. Both players can choose Rematch in the same room. Refresh one screen mid-round to demonstrate recovery.

Each player sees a rotated view of the same rink relative to the other. A phone previews its own drag while the server validates movement, simulates collisions and sends one result to both screens.

FocusTube and Devanagari Multi-OCR already demonstrate application and ML work. ArenaNet gives you a concrete way to discuss ordering, timing, network failures and capacity under load. Every visible feature should make one of these engineering questions easier to explore.

## Follow one shot

1. The browser sends the latest paddle target with a sequence number and match ID. Its socket identifies the seat.
2. At 30 Hz the room advances both paddles and the puck. Four substeps check impacts against moving paddles and rails. Only the server can score a goal.
3. A full snapshot gives both browsers the tick, paddle positions, puck, scores and consumed sequences. A slow screen can skip a picture without losing the next update.
4. Both clients interpolate the puck and opponent at display cadence. A lost connection pauses play and allows the same tab to recover. [Game decision](docs/adr/009-air-hockey.md)

FastAPI serves the page and accepts connections. Uvicorn runs one Python process. Asyncio lets rooms take turns on one event loop while sockets wait for data. The original grid benchmark tracks timing as the number of rooms rises. At the highest tested tier, peak occupancy reached 70 of 100 room slots and the simulation step p99 stayed in the at-most-1 ms bucket. [Loopback baseline](docs/benchmarks/2026-12-30-loopback.md)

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
