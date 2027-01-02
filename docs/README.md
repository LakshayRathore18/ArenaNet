# ArenaNet project walkthrough

[Play ArenaNet](https://arenanet.onrender.com/) · [Run locally](../README.md#run-locally) · [WebSockets from scratch](WEBSOCKETS.md) · [Interview Q&A](INTERVIEW.md)

ArenaNet is online air hockey for two people. One player creates a room, the other joins with an invite code, and the first to five goals wins. Drag with a finger or mouse, or use the arrow keys or WASD. Each player sees their own goal at the bottom.

Imagine a phone shows a block just as a laptop shows a goal. Which one counts? **The server runs the match.** The browsers send where their players want their paddles to go. The server decides what happens to the puck and sends the same result to both screens.

![Two browsers send paddle targets to one server room and receive the full rink](assets/room-flow.svg)

## What runs where?

The page and JavaScript load over HTTP locally or HTTPS on Render. Each browser then opens a **WebSocket** at `/ws`, a connection that stays open so either side can send messages. One Uvicorn worker runs the FastAPI application. Each active room has one task that owns its seats, clock and match.

~~~mermaid
flowchart TD
    A["Browser A"] -->|WebSocket messages| G
    B["Browser B"] -->|WebSocket messages| G
    subgraph server["One Python process"]
        G["Gateway checks requests"]
        G -->|Create, join or resume| D["Registry finds the room"]
        D -->|Admission| R["Room owns the seats and match clock"]
        G -->|Paddle targets and other commands| R
        R -->|Board and both targets| P["Physics calculates the next step"]
        P -->|Next board and score| R
        R -->|Full snapshot| W["Independent sender for each socket"]
    end
    W -->|WebSocket snapshot| A
    W -->|WebSocket snapshot| B
~~~

| Layer | Job | Start reading |
| --- | --- | --- |
| React UI | Renders the lobby, match panel and native dialogs from session state. | [main.jsx](../frontend/src/main.jsx), [notice.jsx](../frontend/src/notice.jsx) |
| Browser session | Opens the socket, handles create and join, tracks the current match and retries a lost connection. | [session.js](../frontend/src/session.js) |
| Browser controls and drawing | Turns drag, taps and keys into targets. Previews the local paddle and draws the rink on a canvas. | [rink.js](../frontend/src/game/rink.js), [board.js](../frontend/src/game/board.js) |
| FastAPI app | Serves the Vite build, exposes health and local diagnostics, and starts and shuts down room management. | [main.py](../backend/app/main.py) |
| WebSocket gateway and protocol | Checks page origin, message size, rate and JSON shape. Routes valid messages and manages the socket reader and sender. | [gateway.py](../backend/app/gateway.py), [protocol.py](../backend/app/protocol.py) |
| Room registry | Creates invite codes, finds rooms and tracks their tasks until cleanup. | [registry.py](../backend/app/registry.py) |
| Room owner | Binds players to seats A and B. Checks which connection, match and phase a command belongs to. Schedules ticks, pauses and rematches. | [room.py](../backend/app/room.py) |
| Physics | Takes the current rink and both targets, then returns the next rink with positions, score and any goal outcome. | [hockey.py](../backend/app/hockey.py) |

## From the invite to the first serve

A **room** is the shared place with an invite and two seats. A **match** is one round inside it. The invite lets a friend take an open seat. Each player also gets a private token that lets the same tab reclaim that seat later.

~~~mermaid
sequenceDiagram
    participant A as Player A
    participant R as Room
    participant B as Player B
    A->>R: Create a room
    R-->>A: Private welcome with seat A and invite
    A-->>B: Share the invite privately
    B->>R: Join with the invite
    R-->>B: Private welcome with seat B
    loop Two rounds of readiness checks
        R-->>A: Draw the rink
        R-->>B: Draw the rink
        A->>R: Ready
        B->>R: Ready
    end
    Note over A,B: Both count down toward one server deadline
    R-->>A: Live rink updates
    R-->>B: Live rink updates
    A->>R: Receiving live updates
    B->>R: Receiving live updates
    Note over R: Release the puck after both confirm and the opening hold ends
~~~

Once both seats are filled, the room enters `SYNCING` and asks both browsers to confirm they can draw the rink. It uses the readiness round trips to estimate delivery delay and sends time remaining from one countdown deadline. This helps both screens show the same digit even when one connection is slower.

When the room enters `RUNNING`, paddles can move while the puck stays centered for at least one second. The server extends the hold until both screens confirm they are receiving live updates. A readiness timeout ends the round without a winner and lets both players try again. [Startup timing](architecture/REFERENCE.md#air-hockey)

## Follow one shot

Suppose A drags right while B holds a key. A **tick** is one step of server physics. ArenaNet aims for 30 ticks per second, about 33 ms apart.

1. **Aim.** The browser previews its own paddle movement and sends a destination with the match ID and a sequence number. B views the rink rotated 180°, so B's browser converts input back to the server's coordinates first.
2. **Choose inputs.** Before a tick, each seat can supply a newer valid target. If A sends 7 and then 8 before the same deadline, the room can use 8 directly. The room applies both seats' targets in one physics step.
3. **Calculate the hit.** Physics moves the paddles toward their targets and advances the puck in four smaller steps. It checks the puck's path relative to a moving paddle for the first approaching contact, so a fast glancing shot can still rebound. The physics function needs only the starting rink and inputs to replay a step.
4. **Send the result.** The room publishes a **snapshot** with the full rink, score, tick and the last input it used for each seat. If it consumed A's sequence 8, A's acknowledgement is `ack: 8`. A **revision** counts published updates, so a pause can increase the revision while the physics tick stays still.
5. **Draw.** Both browsers get the same state for the same revision. They blend between recent server positions to smooth motion and correct the local preview as updates arrive. Their displays can draw at different times.

### When updates arrive late

The room puts the newest snapshot in a one-slot pending buffer for each socket. If a sender is still writing, a newer full snapshot can replace the waiting one. This keeps the room's clock running while network I/O waits. A write that stays blocked for two seconds closes that connection. If the browser receives no fresh state for 250 ms, it restores the last confirmed positions and suspends input until updates return. [Queues and deadlines](architecture/REFERENCE.md#scheduling-and-pressure)

## From a disconnect to the next round

| Event | What happens |
| --- | --- |
| A player closes or loses their connection | After the server detects it, the room pauses physics. Each absent seat has up to 10 seconds to return, with up to 30 seconds of total pause time per round. |
| The same tab refreshes or reconnects | It sends its stored seat token. The server binds a fresh connection, sends its last consumed input number and the current rink, and resumes the interrupted phase when both seats are connected. Old input and cleanup from the replaced socket are ignored. |
| The pause expires | The only present player wins by forfeit. If both are absent, the match is abandoned. |
| A player scores five goals | The room publishes the final score and winner. The full result remains available during the 30-second retention window. |
| Both connected players select Rematch in time | The same room and invite start a new match with a new ID, a fresh rink and input counters. The old ID prevents delayed inputs from steering the new round. |
| The server restarts or redeploys | Its in-memory rooms and tokens disappear. The players need a fresh room and invite. |

[Full room lifecycle](architecture/REFERENCE.md#session-lifecycle) · [Message fields and examples](architecture/REFERENCE.md#wire-contract)

## How to run, verify and deploy it

| Goal | Start here |
| --- | --- |
| Play, see both player views or start a local copy | [Project README](../README.md) |
| Connect a phone and laptop on the same private network | [Two-device guide](guides/TWO_DEVICE_DEMO.md) |
| Run tests and replays | [Developer commands](guides/DEVELOPMENT.md) and [test scenarios](guides/TESTING.md) |
| Publish the game | [Render guide](guides/RENDER.md) and [render.yaml](../render.yaml) |

Vite builds the React client before FastAPI serves it. The app keeps matches in memory. A second worker would have a separate invite registry and could receive a join for a room it cannot find. `/healthz` reports readiness. Local `/metrics` tracks room counts, timing and failure counters, and Render serves the game over HTTPS and WSS with metrics hidden. [Deployment and ownership](architecture/REFERENCE.md#deployment-and-ownership)

Unit tests exercise physics and room deadlines. Integration tests cover sockets, recovery and slow senders. Playwright tests exercise two browser contexts, including touch controls and delayed startup. **Grid Duel** is the original engine kept for compatibility and load tests. Its dated 10 Hz loopback results describe that workload. See the [30 Hz hockey trials](benchmarks/2027-01-02-hockey.md) for measured local concurrency. Hosted capacity remains unmeasured. [Benchmark evidence](benchmarks/2026-12-30-loopback.md)

## Further reference

- [Interview Q&A and demo script](INTERVIEW.md)
- [Technical reference](architecture/REFERENCE.md) · [Design decisions](adr/README.md) · [Research notes](architecture/RESEARCH.md)
- [Task tracker](../TODO.md) · [Roadmap](project/ROADMAP.md) · [Verification history](project/HANDOFF.md)
