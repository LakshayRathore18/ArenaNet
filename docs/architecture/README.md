# How ArenaNet works

[Play](https://arenanet.onrender.com/) · [Documentation](../README.md) · [Technical reference](REFERENCE.md) · [Design decisions](../adr/README.md)

Imagine the puck touches a paddle just as its player drags it away. The phone might show a block while the laptop shows a goal. Who decides? **One server runs the match.** Both browsers send the moves their players want to make. The server calculates the hit once and sends both browsers the result.

![Both players send paddle targets to the same room and receive its full board](../assets/room-flow.svg)

## What runs where?

The page loads over HTTP or HTTPS. Each player then opens a **WebSocket**, a connection that stays open so either side can send a message at any time. Both requests go to the same FastAPI application.

~~~mermaid
flowchart TD
    A["Browser A"] <-->|WebSocket| G
    B["Browser B"] <-->|WebSocket| G
    subgraph server["One Python process"]
        G["Gateway · check each message"]
        G -->|Create, join or resume| D["Registry · find a room by code"]
        D -->|Select room| R["Room · own the round and its clock"]
        G -->|Paddle targets| R
        R -->|Both targets| P["Physics · move the puck and paddles"]
        P -->|New positions and score| R
        R -->|Full board| W["One sender per browser"]
        W -->|Latest update| G
    end
~~~

| Component | What it does | Start reading |
| --- | --- | --- |
| Browser | Displays the lobby, reads controls and draws the rink. | [app.js](../../web/app.js), [rink.js](../../web/rink.js), [board.js](../../web/board.js) |
| Web server | Serves the page and routes connections to `/ws`. | [main.py](../../app/main.py) |
| Gateway | Checks the page origin, message format, size and rate. | [gateway.py](../../app/gateway.py), [protocol.py](../../app/protocol.py) |
| Registry | Maps each invite code to one active room. | [registry.py](../../app/registry.py) |
| Room | Tracks who owns each seat, handles the clock and decides which inputs apply. Only its task changes the match. | [room.py](../../app/room.py) |
| Physics | Calculates movement, rebounds and goals from the previous board and both targets. | [hockey.py](../../app/hockey.py) |
| Diagnostics | Counts room states, failed requests and how long steps take. Available locally. | [metrics.py](../../app/metrics.py) |

## From the invite to the first serve

A **room** holds two seats. A **match** is one game to five inside that room. A rematch keeps the seats and gives the next game a new ID. A late move from the previous game cannot control the new one.

~~~mermaid
sequenceDiagram
    participant A as Player A
    participant R as Room
    participant B as Player B
    A->>R: Create a room
    R-->>A: Seat A and invite code
    A-->>B: Share the code privately
    B->>R: Join with the code
    R-->>B: Seat B
    loop Two readiness checks
        R-->>A: Draw the rink
        R-->>B: Draw the rink
        A->>R: Ready
        B->>R: Ready
    end
    Note over A,B: Both count down to one server deadline
    R-->>A: Start moving, puck at center
    R-->>B: Start moving, puck at center
    A->>R: Receiving live updates
    B->>R: Receiving live updates
    Note over R: Release after both confirm and the opening hold ends
~~~

Why check twice? A phone may still be dismissing its keyboard when it receives the first message. The server uses the quicker round trip to estimate each screen’s delay. It sends the remaining countdown time every 100 ms. A late update cannot restart a digit.

During the first second of play, the paddles can move while the puck waits. If one browser stops receiving updates, the room extends the hold. A readiness timeout ends the round without a winner. Both players can try again. [Timing details](REFERENCE.md#air-hockey)

## Follow one shot

Suppose A drags to the right while B holds a key. A **tick** is one step of server time, about 33 milliseconds during normal play.

1. **Aim.** The browser previews the paddle locally and sends a destination with a sequence number. Player B’s browser reverses its rotated coordinates first.
2. **Choose the moves.** The room takes each seat’s newest valid target at the tick boundary. If A sent moves 7 and 8 in time, only 8 is needed.
3. **Check the hit.** The server moves both paddles and the puck in four small steps. It checks the path between positions so a fast puck can still clip the edge of a paddle.
4. **Send the result.** A **snapshot** contains the full rink, score, tick and last input used for each player. If the server used A’s move 8, A sees `ack: 8`.
5. **Draw.** Each browser animates between recent snapshots. Both players see their own goal at the bottom. A slow connection can skip an old pending snapshot because the next one contains the whole board.

A **revision** counts published snapshots, while a tick counts simulation steps. For example, pausing at tick 40 and reconnecting can produce two newer revisions with the puck still at tick 40.

## What happens when something goes wrong?

| Situation | What players see | Why |
| --- | --- | --- |
| Two guests enter the same invite | One joins. The other sees a room error. | The room processes join requests one at a time. |
| One screen falls behind | The local preview stops after 250 ms without a fresh board. | The browser waits for confirmed positions before continuing. |
| A player refreshes | The opponent sees a pause if the server detects a disconnect. | The same tab can reclaim its seat with a private credential. The old connection loses control. |
| One player stays away | The remaining player wins by forfeit after the allowed pause expires. | Each absence gets up to 10 seconds after detection, with 30 seconds total pause time per match. |
| The server restarts | Active rooms disappear and players need a new invite. | The room, score and credentials live in process memory. |

**Why one worker?** Two independent processes would have different invite lists. One could receive a join for a room created by the other. Scaling beyond one process would require routing players to the process that owns their room. [Scaling decision](../adr/007-scale.md)

## Go deeper

- [Room states and deadlines](REFERENCE.md#session-lifecycle)
- [Message fields and examples](REFERENCE.md#wire-contract)
- [Queue limits and slow connections](REFERENCE.md#scheduling-and-pressure)
- [Practice the demo](../project/INTERVIEW.md) · [Test these scenarios](../TESTING.md)
