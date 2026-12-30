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
| app/room.py | Owns membership and deadlines, plus the sequence history, phase, board and outcome of the current round. P4 adds connection generations for replacement. |
| app/hockey.py | Server-side air hockey physics and scoring. Pure transition from the rink and both paddle targets to the next rink. |
| app/game.py | Pure transition from board and two directions to next board and outcome. No I/O, timers or framework imports. |
| web/ | Plain HTML, CSS, JavaScript and Canvas. Handles the lobby, keyboard and touch input, and rendering of full snapshots. |
| app/metrics.py, tools/load.py | Local aggregate diagnostics and independent simulated browser clients. |
| app/results.py, db/ | Optional asynchronous storage adapter and versioned SQL. No reads during play. |

Use Python 3.12 in WSL2, one event loop and one worker without auto-reload during matches. Start on 127.0.0.1:8000. For two devices, explicitly bind a LAN-reachable address, check Windows/WSL reachability and restrict ingress to the trusted private network. Serve both clients from the same address, configure the exact HTTP origin including port, and derive the socket URL from the page. If WSL networking blocks LAN access, run the same app natively on Windows. Plain HTTP/WS is for isolated testing only. Require HTTPS/WSS before using an untrusted network. Keep diagnostics local.

For an optional [hosted playtest](README.md#deploy-a-render-playtest), Render routes HTTPS and WSS to one web service on `0.0.0.0:$PORT`. Keep one worker and one instance because each process has its own registry. With `RENDER=true`, the default browser origin is `RENDER_EXTERNAL_URL`. A missing URL allows no origin. An explicit `ARENA_ALLOWED_ORIGINS` takes precedence. Hosted requests to `/metrics` always return 404, even from a loopback proxy. Restarts lose rooms and seat credentials.

## Deterministic rules

### Air hockey

Every hockey room and rematch starts with `new_rink()`. In SYNCING the room requests two rounds of readiness replies after rendering. For each seat take half the shorter round trip, capped at 350 ms. Schedule a three-second countdown with a 350 ms lead. Refresh the remaining time every 100 ms. Each browser subtracts its delay estimate and keeps the earliest implied local deadline. A late packet cannot rewind a digit. Asymmetric paths, scheduling and jitter can still offset the displays.

In RUNNING the server accepts paddle targets and holds the puck at center for at least 30 ticks. On tick 6 request a live confirmation. Each browser waits for a paint opportunity and a subsequent update. Until both confirm, keep at least 12 ticks on the opening hold while paddles can move. Each readiness stage (initial sync and live confirmation) has a ten-second timeout. Failure ends the round without a winner and permits a rematch. The opening velocity is (22, 240) units per second toward A. An untouched paddle returns this shot. Subsequent serves retain the shorter 21-tick hold and the original speed.

The browser creates a [rink](app/hockey.py) 480 units wide and 720 high with origin at the top left. A defends the bottom and B defends the top. The server takes each seat's latest target at 30 Hz. The paddles start at (240,620) and (240,100), have radius 30 and move up to 1200 units per second toward the last accepted target. Clamp x to 62–418, A's y to 406–658 and B's y to 62–314. This reserves room for the puck at the rails and center.

Four equal substeps per update bound relative travel to 17.5 units per substep. For each paddle, sweep the radius-16 puck in the paddle's moving frame. Find the first approaching contact at a center distance of 46, checking the starting half first. A tangent alone produces no impulse. Reflect relative velocity, cap speed at 900 and use the remaining substep for rebound travel. Push the puck clear if a faster paddle overtakes it. If both paddles pinch the rebound, hold it on the clear center line for that substep.

Bounce on rails except at the centered 208-unit mouths. A puck reaching the end rail with its center between x=152 and x=328 awards one goal to the opposing end. First to five wins. Otherwise hold the puck at center for 21 ticks while paddles can move. Serves alternate receiving ends, initially toward A. [Air hockey decision](docs/adr/009-air-hockey.md)

### Original v1 Grid Duel workload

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
  WAITING --> COUNTDOWN: grid pair
  WAITING --> SYNCING: hockey pair
  SYNCING --> COUNTDOWN: both screens ready
  SYNCING --> PAUSED: disconnect
  SYNCING --> FINISHED: sync timeout
  PAUSED --> SYNCING: both return
  WAITING --> [*]: expiry or creator leaves
  COUNTDOWN --> RUNNING: shared deadline
  RUNNING --> FINISHED: five goals, sync timeout or legacy game end
  COUNTDOWN --> PAUSED: disconnect
  RUNNING --> PAUSED: disconnect
  PAUSED --> COUNTDOWN: both connected, restore remaining time
  PAUSED --> RUNNING: both connected, wait one tick
  PAUSED --> FINISHED: grace or pause budget expires
  FINISHED --> COUNTDOWN: grid rematch
  FINISHED --> SYNCING: hockey rematch
  FINISHED --> [*]: retention ends
~~~

- One invite and two fixed seats per room. Each round gets its own match UUID. Waiting expires 120 s from creation. Delete the waiting room on creator disconnect. Publish RUNNING at tick 0 after countdown. Schedule the first move one tick later.
- Detect disconnect on close, failed send or transport heartbeat timeout. Configure WebSocket ping interval and timeout at 5 s each. Grace begins when the room owner processes the disconnect. Stop movement, clear both pending turns and record the interrupted phase. Each absent seat has 10 s from its own disconnect. A second disconnect never extends the first deadline. Cap cumulative wall time spent paused at 30 s per round.
- When both return, restore remaining countdown time or schedule the next running tick one period ahead. Time spent paused adds no moves. At earliest applicable expiry, the only present player wins by forfeit. With neither present record abandoned. Process expiry before commands at an exact deadline.
- Publish and retain the final board for 30 s. Remaining sockets and valid resumes get the final state. Ignore further turns and reject joins. If both connected seats vote to rematch before expiry, keep the invite and credentials, clear votes, reset the board, input sequences and pause budget, and start a countdown with a new match UUID. Each seat loses its vote on disconnect or replacement. Votes alone never extend retention. [Rematch decision](docs/adr/008-rematch.md)
- Release sockets, tasks, tokens and mapping on expiry. During graceful shutdown Uvicorn closes sockets and the lifespan cancels and awaits room tasks. A crash loses live state and tokens. On unknown room clear stale credentials and offer a return to the lobby.

## Wire contract

One UTF-8 JSON object per text message on /ws. Require integer v=1 and string type on every message. Fields below are additional required fields unless marked optional. Reject extra keys, coercion, boolean sequence numbers and unknown versions. Use strict Pydantic models. The server owns identity, positions, time and scores. For create, join and resume the browser includes `"game":"hockey"`. Omitting game selects the original grid workload. Mismatched games return unavailable. Both games use the same connection limits, seat binding and rematch protocol.

| Direction | Type | Fields and semantics |
| --- | --- | --- |
| Client first | create | Optional game. Allocate A. |
| Client first | join | code, eight uppercase unambiguous characters from ABCDEFGHJKLMNPQRSTUVWXYZ23456789. Claim B atomically if still waiting. |
| Client first | resume | code, token. The token is a 43-character base64url string without padding. Bind current connection to its seat. |
| Server first success | welcome | match_id UUID string, code, seat A or B, token, ack for this seat. Deliver privately before first snapshot. |
| Client bound | ready | Hockey only. Required match_id UUID and integer rev 1–2147483647 matching the outstanding ready_rev. Accept once per current seat binding during SYNCING or the RUNNING opening hold. |
| Client bound | paddle | Hockey target. Required match_id UUID, seq 1–2147483647 and integer x 0–480 and y 0–720. Only RUNNING in a hockey room. |
| Client bound | turn | seq integer 1 through 2147483647, dir N/E/S/W, match_id UUID string. Only RUNNING. The first round also accepts a missing or null match_id for existing clients. |
| Client bound | rematch | match_id UUID string of the finished round. One vote per active seat while both seats are connected. |
| Server bound | snapshot | match_id, rev, phase, tick, remaining_ms, players, game-specific fields, outcome, optional previous_match_id and rematch_ready. |
| Server rejection | error | reason from invalid, unavailable, full, busy, rate_limited. Close failed admissions. Ignore stale, reversed and out-of-phase turns without ack advance. |

Example input is `{"v":1,"type":"turn","seq":7,"dir":"N"}`. Generate codes with secrets.choice and separate seat credentials with secrets.token_urlsafe(32). Never include secrets in URLs, logs, public state or database. Possession permits replacement even if the previous socket looks alive. Bind a fresh outbox as the new seat generation, clear that seat's pending turn, close the previous socket with private code 4001 and ignore messages and disconnects carrying old outboxes. Keep the token stable until room deletion. A copied token can take over a seat.

- rev starts at 1 and increases per published state across the room's lifetime. Broadcast identical immutable data to both seats. remaining_ms is null except during waiting, syncing, countdown, pause or retention, where it gives time until the next deadline at publication. Browsers can animate that timer locally without advancing the phase. Every snapshot of a rematch includes previous_match_id. Snapshots with pending rematch votes include rematch_ready, an array of seat labels.
- Hockey snapshots carry game `hockey`, puck {x,y}, integer serve_ticks and players A and B with x, y, score, connected and ack. Unclaimed B is null. While waiting for replies include ready_rev, the revision that first requested them. During countdown include delay_ms keyed by A and B. Terminal reasons are goals, forfeit, abandoned or sync_timeout.
- For grid rooms, players is an object keyed by A and B. Unclaimed B is null. Each player has x, y, dir, connected, crashed and ack. occupied is the sorted list of blocked cell indices (y × 31 + x), including heads. Before B joins only A is present. outcome is null until terminal, then an object with winner A, B or null and reason collision, limit, forfeit or abandoned. A null winner on collision or limit means draw.
- Start seq at 1 each round. Accept gaps. Keep the highest valid pending sequence above both ack and any pending turn. For grid turns re-evaluate against the current heading at consumption. ack is the last consumed sequence, including straight turns. A higher ack can supersede an intermediate turn. Use exact ack matches when measuring latency. After replacement begin at welcome.ack + 1. An established connection only accepts increasing revisions and follows a new match UUID if the snapshot names the currently bound match as its predecessor. A fresh connection binds to the match in its private welcome.

### Example messages for tests

An air hockey pair sends `{"v":1,"type":"create","game":"hockey"}` and `{"v":1,"type":"join","game":"hockey","code":"ABCD2345"}`. For each distinct ready_rev, each sends a reply such as `{"v":1,"type":"ready","match_id":"00000000-0000-4000-8000-000000000001","rev":2}`. After the countdown a target looks like `{"v":1,"type":"paddle","seq":1,"match_id":"00000000-0000-4000-8000-000000000001","x":200,"y":550}`.

The following are two original grid client messages on separate connections, then one shared start state after the countdown. Each browser receives a private welcome before its first snapshot.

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

Use unavailable for unknown rooms or failed credentials, full for closed joins, busy for capacity, invalid for malformed messages and rate_limited for excess traffic. Reject a disallowed Origin before accepting the upgrade. For an accepted socket, send an error when possible before closing. Ignore repeated rematch votes and commands scoped to an obsolete match or connection.

## Browser behavior

The browser derives `/ws` from the page address and chooses `ws` or `wss` to match the page. Both players defend the bottom using drag, taps, mouse or arrows/WASD. B rotates the canvas and maps input back into server coordinates. After a RUNNING snapshot, send the latest target at most once per 42 ms and coalesce while the socket has buffered data.

Interpolate the puck and both paddles together. Weight each new arrival interval by 25% and bound the blend to one or two ticks. Early updates start from the current interpolated positions. Skip the blend across goals, phase changes, gaps over two ticks or a change of more than 90 degrees in the puck's bearing from either paddle. Preview local input at paddle speed with a lead of at most 80 units and at most 70% of the remaining edge gap to the puck. Only the server can award a block or goal. After 250 ms without a fresh snapshot, restore confirmed positions and suspend input until fresh state arrives.

During the countdown, the browser tracks a held pointer or key locally. It sends only after RUNNING and discards released controls. The opening prompt and goal banners leave the rink interactive. Room errors, connection changes and final results use native dialogs. The server's PAUSED state allows recovery and a return to play dismisses the dialog. Only FINISHED declares an outcome. The result dialog lists the local score first, then the opponent's. Rematch availability follows connection and vote state.

Optional Stats shows the latest exact sequence acknowledgement time from up to eight recent sends and canvas draws per second. Leaving closes the socket, clears credentials and returns to the lobby. [Two-device setup](docs/TWO_DEVICE_DEMO.md)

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

Use a bounded asyncio.Queue of 32 commands per room. The gateway submits join, resume, paddle, turn, rematch and disconnect with the socket's outbox as its connection identity. The room loop waits for a command with a timeout to the next monotonic deadline. It checks deadlines before each command, including under continuous traffic. Turns processed after the boundary apply to the next step. Each seat keeps its latest eligible turn. The owner does all of this without awaiting network or database operations. On queue overflow the gateway rejects admission or closes the offending input stream. Disconnect waits for queue space or room termination outside the owner. Cancelled admissions are skipped, and failed welcomes follow the normal disconnect rules.

Schedule steps from absolute deadlines spaced 1/30 s apart for hockey and 100 ms for grid. Advance one step when due. If the next deadline is already past, count an overrun and rebase to now plus one tick. Avoid bursts of catch-up moves. Record lateness before rebasing.

Publish a full snapshot on every transition and active tick. Serialize once. Give each connection a private welcome followed by a single replaceable pending snapshot and a dedicated sender. A terminal snapshot replaces older pending state and stays available until retention ends. Close a sender blocked for 2 s. Its disconnect pauses an active match. Other rooms keep their own deadlines. Transport buffers still consume memory.

Start with 100 rooms, 256 accepted sockets including those waiting for a first message, a 5 s admission timeout, a 512-byte inbound limit at transport and model boundaries, and 30 incoming paddle, turn or rematch commands per second per connection in a fixed monotonic window. Require exactly one listed Origin. Reject invalid origins or excess connections before upgrade with HTTP 403. On an accepted socket use 1008 for malformed input, 1009 for oversized messages and 1013 for overload. The transport can close an oversized message before any JSON error is sent. The supported [launch command](README.md#run-locally) selects Uvicorn's legacy WebSocket backend for its configurable receive queue. The limits bound local resources. See the [measurement register](docs/TESTING.md#results-register) for tested tiers.

## Observability

The loopback-only `/metrics` endpoint exposes aggregate process counters, room counts by phase and cumulative timing histograms. Tick lateness, game step time and serialization time have separate histograms. Application bytes count successful WebSocket text sends. Disconnect causes reflect what the gateway can observe, so a transport timeout can appear as a generic transport close. Room lifecycle logs include UTC timestamp, match UUID, phase, tick and reason where applicable. [Measurement contract](docs/TESTING.md#p5-measurement-contract)

## Elective storage and growth

One table **match_results**. Primary key match_id UUID, started_at and finished_at timestamptz (UTC, countdown start and terminal time), ticks integer ≥0, winner nullable text A/B, reason constrained text as above, rules_version integer. Check timestamps ordered and legal winner/reason combinations. No row for an empty lobby. A separate task drains a 100-item results queue using async psycopg. Insert once per terminal transition with ON CONFLICT (match_id) DO NOTHING. Retry transient failures twice with bounded waits and record drops. Queue overflow, prolonged outage or process death can lose summaries. Gameplay never waits. Verify using SQL, no history endpoint required.

Increasing workers today splits room lookup. Measure first. If capacity misses persist, separate event-loop delay, serialization, simulation and generator saturation. Optimize the measured bottleneck and repeat the same workload. If one host remains insufficient, assign each room one owner process and route create, join and resume through a directory with ownership expiry and fencing. Existing games still fail on owner loss unless a later recovery design checkpoints state. Redis or a broker alone cannot restore a room.
