# ArenaNet | Architecture

ArenaNet serves a browser lobby and runs invite-only, server-authoritative matches over WebSockets. P4 adds recovery, P5 adds metrics and P6 is elective. The numbers below are initial settings. See [research](docs/RESEARCH.md), [decisions](docs/adr/README.md) and [tests](docs/TESTING.md).

## Deployment and ownership

Uvicorn starts one FastAPI application. Its lifespan creates a registry and gateway on startup and shuts down the registry on exit. `GET /healthz` returns HTTP 200 and `{"status":"ok"}` while ready, or 503 outside the active lifespan. The dashed storage path is elective.

~~~mermaid
flowchart LR
  A[Browser A] <-->|HTTP and WS| G
  B[Browser B] <-->|HTTP and WS| G
  subgraph server["One Uvicorn worker"]
    G[FastAPI gateway] --> R[Room registry]
    R --> M[One asyncio task per room]
    M --> S[Pure simulation]
    S --> M
    M --> W[One writer per socket]
    W --> G
    M --> Q[Optional bounded results queue]
  end
  Q -.-> D[(PostgreSQL)]
~~~

| Location | Responsibility and boundary |
| --- | --- |
| app/main.py | App factory and lifespan. Serves the page at `/` and its assets under `/static`. Mounts `/ws` and `/healthz`. |
| app/protocol.py, app/gateway.py | Strict v1 models, handshake, admission, and one reader and writer per established WebSocket. |
| app/registry.py | Maps invite codes to rooms, registers an unused code before yielding and removes an entry only if it still references that room. |
| app/room.py | Owns membership, deadlines, sequence history, phase, board and outcome for one match. P4 adds connection generations for replacement. |
| app/game.py | Pure transition from board and two directions to next board and outcome. No I/O, timers or framework imports. |
| web/ | Plain HTML, CSS, JavaScript and Canvas. Handles the lobby, keyboard input and rendering of full snapshots. |
| app/metrics.py, tools/load.py | Local aggregate diagnostics and independent simulated browser clients. |
| app/results.py, db/ | Optional asynchronous storage adapter and versioned SQL. No reads during play. |

Use Python 3.12 in WSL2, one event loop and one worker without auto-reload during matches. Start on 127.0.0.1:8000. For two devices, explicitly bind a LAN-reachable address, check Windows/WSL reachability and restrict ingress to the trusted private network. Serve both clients from the same address, configure the exact HTTP origin including port, and derive the socket URL from the page. If WSL networking blocks LAN access, run the same app natively on Windows. Plain HTTP/WS is for isolated testing only. Require HTTPS/WSS before using an untrusted network. Keep diagnostics local.

## Deterministic rules

In [app/game.py](app/game.py), `new_game()` creates a full two-seat board. `step(state, turns)` takes a mapping such as `{"A": "N"}` and returns a frozen game state with players `a` and `b`, occupied coordinate pairs, tick and outcome. The previous state stays intact. A missing or reversing turn continues straight. An unknown seat or direction on an active board raises `ValueError`. On a crash the direction records the attempted move. A terminal board is returned unchanged.

The room selects inputs and tracks acknowledgements. It checks `is_reverse` against the starting heading before replacing a pending turn and handles session outcomes such as forfeits. The snapshot serializer converts coordinates to sorted cell indices.

Use integer coordinates with origin at upper left, x right, y down. Board width 31, height 21. A starts at (3,6) facing E and B at (27,14) facing W. Both initial cells are occupied. Occupied cells stay blocked, including heads. Before the first move tick is 0.

1. Consume at most one turn per seat per step. N, E, S, W are the only directions. Compare reversals to the heading at the start of the tick. Straight is legal. If no turn, continue straight.
2. Compute both destination cells against the **same pre-step board**. Outside the board or already occupied means crash. Same destination crashes both. A head swap hits two occupied cells.
3. Increment tick once even on impact. Move surviving heads and mark their destinations. Keep crashed heads at their last valid location with a crashed flag. One crash awards the other seat victory, two give a draw. On safe tick 200 declare a draw. Collision takes priority.
4. Freeze the terminal board. Running time at nominal speed is at most 20 seconds. Doing nothing causes a draw on tick 28. Countdown text should prompt players to turn before the wall.

## Session lifecycle

~~~mermaid
stateDiagram-v2
  [*] --> WAITING: create
  WAITING --> COUNTDOWN: second seat
  WAITING --> [*]: expiry or creator leaves
  COUNTDOWN --> RUNNING: 3 seconds
  RUNNING --> FINISHED: collision or limit
  COUNTDOWN --> PAUSED: disconnect
  RUNNING --> PAUSED: disconnect
  PAUSED --> COUNTDOWN: both connected, restore remaining time
  PAUSED --> RUNNING: both connected, wait one tick
  PAUSED --> FINISHED: grace or pause budget expires
  FINISHED --> [*]: retention ends
~~~

- One invite, one match UUID, two fixed seats, no spectators. Waiting expires 120 s from creation. Delete the waiting room on creator disconnect. Publish RUNNING at tick 0 after countdown. Schedule the first move 100 ms later.
- Detect disconnect on close, failed send or transport heartbeat timeout. Configure WebSocket ping interval and timeout at 5 s each. Grace begins when the room owner processes the disconnect. Stop movement, clear both pending turns and record the interrupted phase. Each absent seat has 10 s from its own disconnect. A second disconnect never extends the first deadline. Cap cumulative wall time spent paused at 30 s per room.
- When both return, restore remaining countdown time or schedule the next running tick 100 ms ahead. Time spent paused adds no moves. At earliest applicable expiry, the only present player wins by forfeit. With neither present record abandoned. Process expiry before commands at an exact deadline.
- Finish once, publish final state and retain the room for 30 s. Remaining sockets and valid resumes get the final state. Ignore further turns and reject joins. Release sockets, tasks, tokens and mapping on expiry. New game creates a fresh room. During graceful shutdown Uvicorn closes sockets and the lifespan cancels and awaits room tasks. A crash loses live state and tokens. On unknown room clear stale credentials and offer a new game.

## Wire contract

One UTF-8 JSON object per text message on /ws. Require integer v=1 and string type on every message. Fields below are additional required fields unless marked optional. Reject extra keys, coercion, boolean sequence numbers and unknown versions. Use strict Pydantic models. No client-supplied identity, position, timestamp or score.

| Direction | Type | Fields and semantics |
| --- | --- | --- |
| Client first | create | None. Allocate A. |
| Client first | join | code, eight uppercase unambiguous characters from ABCDEFGHJKLMNPQRSTUVWXYZ23456789. Claim B atomically if still waiting. |
| Client first | resume | code, token. The token is a 43-character base64url string without padding. Bind current connection to its seat. |
| Server first success | welcome | match_id UUID string, code, seat A or B, token, ack for this seat. Deliver privately before first snapshot. |
| Client bound | turn | seq integer 1 through 2147483647, dir N/E/S/W. Only RUNNING. |
| Server bound | snapshot | match_id, rev, phase, tick, remaining_ms, players, occupied, outcome as specified below. |
| Server rejection | error | reason from invalid, unavailable, full, busy, rate_limited. Close failed admissions. Ignore stale, reversed and out-of-phase turns without ack advance. |

Example input is `{"v":1,"type":"turn","seq":7,"dir":"N"}`. Generate codes with secrets.choice and separate seat credentials with secrets.token_urlsafe(32). Never include secrets in URLs, logs, public state or database. Possession permits replacement even if the previous socket looks alive. Bind a fresh outbox as the new seat generation, clear that seat's pending turn, close the previous socket with private code 4001 and ignore messages and disconnects carrying old outboxes. Keep the token stable until room deletion. A copied token can take over a seat.

- rev starts at 1 and increases per published state including membership changes. Broadcast identical immutable data to both seats. remaining_ms is null except during waiting, countdown, pause or retention, where it gives time until the next deadline at publication. Browsers can animate that timer locally without advancing the phase.
- players is an object keyed by A and B. Unclaimed B is null. Each player has x, y, dir, connected, crashed and ack. occupied is the sorted list of blocked cell indices (y × 31 + x), including heads. Before B joins only A is present. outcome is null until terminal, then an object with winner A, B or null and reason collision, limit, forfeit or abandoned. A null winner on collision or limit means draw.
- Start seq at 1. Accept gaps. Keep the highest valid pending sequence above both ack and any pending turn. Re-evaluate against the current heading at consumption. ack is the last consumed sequence, including straight turns. A higher ack can supersede an intermediate turn. Use exact ack matches when measuring latency. After replacement begin at welcome.ack + 1. Ignore snapshots of other matches and nonincreasing revisions within a connection. A fresh connection accepts its first snapshot unconditionally.

### Example messages for tests

The following are two client messages on separate connections, then one shared start state after the countdown. Each browser receives a private welcome before its first snapshot.

~~~json
{"v":1,"type":"create"}
~~~

~~~json
{"v":1,"type":"join","code":"ABCD2345"}
~~~

~~~json
{
  "v":1, "type":"snapshot", "match_id":"00000000-0000-4000-8000-000000000001",
  "rev":3, "phase":"RUNNING", "tick":0, "remaining_ms":null,
  "players":{
    "A":{"x":3,"y":6,"dir":"E","connected":true,"crashed":false,"ack":0},
    "B":{"x":27,"y":14,"dir":"W","connected":true,"crashed":false,"ack":0}
  },
  "occupied":[189,461], "outcome":null
}
~~~

Use unavailable for unknown rooms or failed credentials, full for closed joins, busy for capacity, invalid for malformed messages and rate_limited for excess traffic. Reject a disallowed Origin before accepting the upgrade. For an accepted socket, send an error when possible before closing. An intentional new game closes the previous socket, clears its credentials and ignores old callbacks.

## Browser behavior

The browser derives `/ws` from the page address and chooses `ws` or `wss` to match the page. It sends turns only during RUNNING, suppresses key repeats and draws only newly accepted snapshots. The countdown animates locally from the last server update and waits for an explicit RUNNING snapshot before enabling movement. Heads use distinct shapes and colors. Trails use one color because occupied cells carry no player identity. Leaving closes the socket, resets local state and returns to the lobby. [Two-device setup](docs/TWO_DEVICE_DEMO.md)

After welcome the browser stores the code and token in the tab's `sessionStorage`. On reload or unexpected loss it tries resume immediately, then after 0.5, 1, 2 and 4 s between attempts. It preserves the last board during reconnect and waits for fresh state before sending input. It stops retrying on explicit replacement, unavailable or invalid seat, room closure, user exit or budget exhaustion. Reloading a waiting room can lose the invite if the server processed the creator's disconnect first.

## Scheduling and pressure

~~~mermaid
sequenceDiagram
  participant A as A
  participant R as Room
  participant B as B
  A->>R: create
  R-->>A: welcome then WAITING
  B->>R: join with code
  R-->>B: welcome then COUNTDOWN
  R-->>A: COUNTDOWN
  Note over A,B: RUNNING after countdown
  A->>R: turn seq 7 N
  B->>R: turn seq 4 W
  Note over R: consume together at tick boundary
  R-->>A: snapshot with ack 7 and 4
  R-->>B: same revision
~~~

Use a bounded asyncio.Queue of 32 commands per room. The gateway submits join, resume, turn and disconnect with the socket's outbox as its connection identity. The room loop waits for a command with a timeout to the next monotonic deadline. It checks deadlines before each command, including under continuous traffic. Turns processed after the boundary apply to the next step. Each seat keeps its latest eligible turn. The owner does all of this without awaiting network or database operations. On queue overflow the gateway rejects admission or closes the offending input stream. Disconnect waits for queue space or room termination outside the owner. Cancelled admissions are skipped, and failed welcomes follow the normal disconnect rules.

Schedule steps from absolute deadlines spaced 100 ms apart. Advance one step when due. If the next deadline is already past, count an overrun and rebase to now + 100 ms. Avoid bursts of catch-up moves. Record lateness before rebasing.

Publish a full snapshot on every transition and active tick. Serialize once. Give each connection a private welcome followed by a single replaceable pending snapshot and a dedicated sender. A terminal snapshot replaces older pending state and stays available until retention ends. Close a sender blocked for 2 s. Its disconnect pauses an active match. Other rooms keep their own deadlines. Transport buffers still consume memory.

Start with 100 rooms, 256 accepted sockets including those waiting for a first message, a 5 s admission timeout, a 512-byte inbound limit at transport and model boundaries, and 30 incoming turns per second per connection in a fixed monotonic window. Require exactly one listed Origin. Reject invalid origins or excess connections before upgrade with HTTP 403. On an accepted socket use 1008 for malformed input, 1009 for oversized messages and 1013 for overload. The transport can close an oversized message before any JSON error is sent. The supported [launch command](README.md#run-locally) selects Uvicorn's legacy WebSocket backend for its configurable receive queue. The limits bound local resources. See the [measurement register](docs/TESTING.md#results-register) for tested tiers.

## Observability

The loopback-only `/metrics` endpoint exposes aggregate process counters, room counts by phase and cumulative timing histograms. Tick lateness, game step time and serialization time have separate histograms. Application bytes count successful WebSocket text sends. Disconnect causes reflect what the gateway can observe, so a transport timeout can appear as a generic transport close. Room lifecycle logs include UTC timestamp, match UUID, phase, tick and reason where applicable. [Measurement contract](docs/TESTING.md#p5-measurement-contract)

## Elective storage and growth

One table **match_results**. Primary key match_id UUID, started_at and finished_at timestamptz (UTC, countdown start and terminal time), ticks smallint 0–200, winner nullable text A/B, reason constrained text as above, rules_version integer. Check timestamps ordered and legal winner/reason combinations. No row for an empty lobby. A separate task drains a 100-item results queue using async psycopg. Insert once per terminal transition with ON CONFLICT (match_id) DO NOTHING. Retry transient failures twice with bounded waits and record drops. Queue overflow, prolonged outage or process death can lose summaries. Gameplay never waits. Verify using SQL, no history endpoint required.

Increasing workers today splits room lookup. Measure first. If capacity misses persist, separate event-loop delay, serialization, simulation and generator saturation. Optimize the measured bottleneck and repeat the same workload. If one host remains insufficient, assign each room one owner process and route create, join and resume through a directory with ownership expiry and fencing. Existing games still fail on owner loss unless a later recovery design checkpoints state. Redis or a broker alone cannot restore a room.
