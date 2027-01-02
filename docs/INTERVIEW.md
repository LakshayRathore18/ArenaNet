# ArenaNet interview Q&A

[Project walkthrough](README.md) · [Technical reference](architecture/REFERENCE.md) · [Verification history](project/HANDOFF.md)

## 30-second introduction

“ArenaNet is an online air hockey game for two people. A player creates a room, shares an invite and plays to five goals. A single Python task per room decides puck movement, goals and scores, so both players get the same result. The browser previews your paddle for quick controls. I tested the parts that are easy to miss during a quick demo, including delayed startup, a slow connection and reconnecting during a round.”

[Show the room diagram](README.md) and trace a drag from the phone to the laptop. The [paired screenshots](../README.md#one-match-two-views) show the same tick from both seats.

## Two-minute backend demo

Open the [chart](../README.md#how-much-load-did-one-worker-handle), [trace](../backend/tests/integration/test_live.py) and [pressure test](../backend/tests/integration/test_pressure.py) first. Use the project environment and set `ARENA_RUN_LIVE=1`. The demo uses loopback and controlled failures.

| Time | Show | What to explain |
| --- | --- | --- |
| 0:00–0:30 | Run `python -m pytest -q -s backend/tests/integration/test_live.py -k hockey_trace`. | A sends a paddle target at x = 250. The gateway validates it, the room consumes it on a tick and both sockets see ack 1. The elapsed time ends when A decodes the snapshot. Paint comes later. |
| 0:30–1:00 | Open [Room._dispatch and _advance](../backend/app/room.py). | Only the room owner changes the board. Both paddles act on the same step. The newest valid target can replace an older one before a tick. A second independent worker could receive a join for an invite held only by the first. |
| 1:00–1:30 | Run `python -m pytest -q backend/tests/integration/test_pressure.py -k "blocked_sender and hockey"`. | The stalled seat has one pending snapshot. Its room pauses at tick 5 after a send timeout. The second room acknowledges sequence 5. The first player reconnects to the same puck and tick. |
| 1:30–2:00 | Show the chart and [paired experiment](benchmarks/2027-01-02-hockey.md#compression-experiment). | One worker held 25 pairs locally. Fewer than 0.01% of scheduled sends were skipped at this tier. Disabling compression saved about 12 MiB of peak server memory, but CPU rose twice and fell once. Keep the default until remote trials can quantify the network trade-off. |

**Questions to practice**

- **Why can a valid input disappear?** A newer target may replace it before physics, or a later snapshot may replace the one that first showed its acknowledgement.
- **Did the generator keep up?** At 25 pairs it skipped 50 of 787,104 slots. Its p95 scheduling delay stayed within 12.30 ms in each run. Pair counts held across all one-second samples.
- **Why can another worker break joining?** Each process owns a separate registry. Both players and any reconnect must reach the owner of their room.
- **When would you change this design?** If measured demand exceeded repeatable single-worker performance, profile the first limit and test room-aware routing. If memory were the constraint, revisit compression with actual wire-byte measurements.

### Résumé bullet

- Benchmarked a 30 Hz Python WebSocket game with 50 simulated clients across 25 rooms on one local worker, measuring sub-50 ms p95 input acknowledgement in three five-minute trials and zero disagreements across 707,723 shared state revisions.

[Evidence and measurement windows](benchmarks/2027-01-02-hockey.md)

## Four-minute demo

| Time | What to show | Point to explain |
|---|---|---|
| 0:00–0:45 | Start the documented one-worker command. Show health and invite a second person from another device. | HTTP serves the page. The socket binds a private player seat. The invite finds a room. |
| 0:45–1:30 | Both drag a paddle. Compare the score and final tick. | Each browser previews its own movement. The room settles contacts and goals for both players. |
| 1:30–2:15 | Both choose Rematch. Reload during play. Show the pause and same seat continuing. | Detection, grace period, complete snapshot and obsolete socket cleanup are distinct concerns. |
| 2:15–3:00 | Show a healthy second room during a delayed send test. Explain what a process restart loses. | Independent room ownership and bounded writers limit the effect of slow peers. All rooms still share one CPU scheduling loop. |
| 3:00–4:00 | Show one dated benchmark, a failure trace and a limitation. | Explain why a dropped connection can recover while restarting the server clears the room. |

For an offline demo, show the documented physics replay and the paired screenshots. Identify recorded and automated results when you present them. [Replay commands](guides/DEVELOPMENT.md#replay-a-round-without-a-server)

## Questions by topic

[Architecture](#architecture-and-design) · [Networking](#networking-and-admission) · [Physics and timing](#physics-and-timing) · [Browser and latency](#browser-and-latency) · [Recovery](#recovery-and-rematches) · [Testing and debugging](#testing-and-debugging) · [Deployment and scaling](#deployment-and-scaling)

### Architecture and design

1. **What did you build?** A browser-based game where two people join a private room and play air hockey to five goals. The project also covers the real-time backend needed to start, synchronize, pause, recover and replay that match.
2. **How does a drag on the phone become movement on the opponent's screen?** `rink.js` converts the drag to a target and `app.js` sends it over the WebSocket. The gateway validates it, the room selects the latest input at a tick, and `hockey.step` calculates the new rink. The room publishes the resulting snapshot and both browsers draw it. [Follow one shot](README.md#follow-one-shot)
3. **Why a server-authoritative game?** One place decides collisions, goals and winners. Each browser controls what it draws and requests movement, while both scores come from the same server calculation.
4. **What is the difference between a room, seat and match?** The room holds an invite and two seats. A seat is a player's slot and active connection binding. A match is one round with its own ID. A rematch reuses the room and seats and gets a fresh match ID.
5. **Why one task per room?** The task serializes joins, disconnects, rematch votes and tick ordering for that room. That gives each decision a clear place in the timeline. Other rooms have their own tasks on the same event loop. [Ownership decision](adr/004-ownership.md)
6. **Why Python and FastAPI?** FastAPI serves HTML and WebSocket routes in the same app. Python's async I/O handles many waiting connections while keeping the code readable. A CPU-heavy physics step would still occupy the event loop, so I would measure it before changing runtimes. [Runtime decision](adr/002-runtime.md)
7. **Where would you change a rule or a UI behavior?** Collision and scoring rules are in `backend/app/hockey.py`. Phase timing and seat rules are in `backend/app/room.py`. Pointer and keyboard handling is in `frontend/src/game/rink.js`. React screens live in `frontend/src/main.jsx` and `frontend/src/notice.jsx`, and `frontend/src/session.js` owns the socket and reconnect state. [Source map](README.md#what-runs-where)
8. **Why did the browser game change from Grid Duel to air hockey?** Grid Duel made simultaneous moves and collisions easy to test. Air hockey gave the phone a direct drag control and made the effect of client preview and network delay easier to see. The grid engine still runs the original compatibility tests and load workload. [Air hockey decision](adr/009-air-hockey.md)

### Networking and admission

[WebSockets from scratch](WEBSOCKETS.md) walks through the handshake, a live ArenaNet message and a DevTools exercise.

1. **Why WebSockets?** Once the page loads, both sides need to send independently. The browser sends a target when the player moves, and the server can push a snapshot or pause as soon as it happens. A single persistent WebSocket supports both directions.
2. **What happens on create and join?** Create allocates a room and binds seat A. B supplies the invite code, the registry finds the room, and the room task grants B if the seat is free. Each receives a private welcome followed by a shared snapshot.
3. **Can two guests claim the second seat at once?** They can send requests at the same time. The room processes them in order. The first eligible join binds B, and the second sees a room-full error.
4. **What does the server validate?** It checks the page origin at upgrade and limits inbound size and rate. The protocol checks version, message type and field shapes. The room checks the phase, match ID and active socket binding before accepting an action. [Wire contract](architecture/REFERENCE.md#wire-contract)
5. **Is the invite code the same as a seat credential?** The invite lets someone find a room and request the open seat. A private token lets its holder reclaim an occupied seat. The browser keeps that token in tab-scoped session storage and sends it in the resume message. Shared snapshots carry no token.
6. **What limits apply when a client sends too much?** In the documented setup, inbound messages are capped at 512 bytes and gameplay requests at 30 per second per connection. Room commands are also bounded. Overload can reject admission or close the offending input stream. [Queue and connection limits](architecture/REFERENCE.md#scheduling-and-pressure)
7. **Why send full snapshots? When would you use deltas?** A rink state is small, and each full snapshot is independently usable. This simplifies dropping stale updates and reconnecting. A larger world could justify deltas to save bytes, with versioning and a way to request a full state when a client falls behind.
8. **What happens if a socket is slow?** Each socket has a separate sender and one replaceable pending snapshot. A newer board can replace the unsent one while a previous write is in flight. A blocked write eventually times out. The room task stays free to advance its clock. [Pressure tests](../backend/tests/integration/test_pressure.py)

### Physics and timing

1. **What is a tick, and why 30 Hz?** A tick advances the rink by one fixed step, about 33 ms of simulation time. Thirty updates per second give air hockey frequent movement and collision checks while limiting server and network work. Browsers draw between updates to smooth motion.
2. **What if both players move at the same time?** At each tick deadline the room takes the latest eligible target for each seat. If both arrived in time, the same step uses both targets. Inputs processed on opposite sides of the deadline can apply on different ticks.
3. **What makes the simulation deterministic?** Given the same starting rink and selected targets, `step` returns the same result without reading the network or clock. Live arrival times can change which targets the room selects. A replay records the selected inputs.
4. **How do you prevent a fast puck from passing through the edge of a paddle?** The server divides each tick into four substeps. Within a substep it checks the puck's path relative to the paddle and finds the first approaching contact. It reflects the velocity there and uses the rest of the substep to move the puck after the hit. [Physics rules](architecture/REFERENCE.md#air-hockey)
5. **Can the browser teleport a paddle or award itself a goal?** The input contains a target. The server clamps it to the seat's allowed side and moves the paddle at a capped speed. The server awards a goal when the puck reaches the end within the goal opening.
6. **What if the event loop wakes up late?** The room uses absolute deadlines on a monotonic clock and checks due work before the next command. After a stall it runs one step and shifts the next deadline forward if it would already be overdue. This avoids a burst of catch-up moves.
7. **What is a tick versus a revision?** A tick counts physics steps. A revision counts published room updates. A pause publishes a newer revision while the puck stays frozen on the same tick.

### Browser and latency

1. **Why do both players see their goal at the bottom?** The server uses one shared coordinate system. B's browser rotates the view 180 degrees and reverses the transform when sending input. Both users steer from the same comfortable screen edge.
2. **What is the difference between preview and interpolation?** Preview moves your own paddle toward your current input before confirmation. Interpolation blends positions between server snapshots to smooth movement. Fresh snapshots correct the preview. [Browser behavior](architecture/REFERENCE.md#browser-behavior)
3. **Why limit preview near the puck?** A phone might draw a paddle in place before its target reaches the server. A big preview could make a goal look like a block. The preview shrinks near the puck and resets to confirmed positions if updates stall.
4. **What does synchronized mean here?** Both browsers that receive the same match and revision receive identical public state. Each browser draws on its own frame schedule, so their pixels and countdown displays can update at slightly different times.
5. **How do you synchronize the countdown and opening shot?** The room collects two readiness replies per seat, estimates delivery delay and refreshes time remaining from one deadline. Once running, it lets both players move and holds the puck until both browsers confirm live updates and the opening hold has elapsed.
6. **What does an input acknowledgement measure?** `ack` is the last sequence the room consumed for that seat. Exact acknowledgement time includes input travel, waiting for the tick and snapshot delivery. The optional Stats display measures send to acknowledgement, and the Playwright timing probe can measure through the draw call. A later, higher ack may mean the earlier input was superseded. [Measurement contract](guides/TESTING.md#p5-measurement-contract)
7. **Why can localhost still feel delayed?** An air hockey input arriving just after a tick can wait almost 33 ms for the next one. Event-loop scheduling, browser rendering and any interpolation add more time. Socket ping alone measures a different path.

### Recovery and rematches

1. **What happens if someone loses Wi-Fi?** When the server detects disconnect, it freezes the round. Each missing seat has up to 10 seconds from detection, subject to a 30-second total pause budget for the round. Silent loss may only be detected after the transport heartbeat times out.
2. **What happens when the same tab refreshes?** The tab reloads its session credential, opens a new socket and requests its seat. The server sends the consumed input sequence and a complete snapshot so the browser can redraw and continue with the next sequence.
3. **How do you stop a replaced socket from changing the match?** Each socket gets its own outbox, which doubles as its connection identity. The room tests that identity on input and disconnect. A delayed cleanup from the old socket therefore leaves the replacement bound.
4. **What if a player never comes back?** Once the applicable deadline expires, the only present seat wins by forfeit. If both are absent, the room records abandonment. The room processes an expiry before a command at the exact same deadline.
5. **How do rematches work?** Both connected players vote within the 30-second result window. The room keeps their invite and seats, resets the board and input sequences, and creates a new match ID. A late target still carrying the old ID cannot move anything in the new match.
6. **Which data survives a restart?** Source code and deployment configuration survive. Active rooms, scores and resume tokens live in memory and disappear when the process restarts. A new invite is needed after restart. [Session lifecycle](architecture/REFERENCE.md#session-lifecycle)

### Testing and debugging

1. **How did you test it end to end?** Playwright runs independent browser contexts against a local server. The suite creates a room, joins it, verifies movement, compares both terminal states, refreshes a seat and exercises a same-room rematch. Touch and small viewports are exercised with browser emulation. [Test scenarios](guides/TESTING.md)
2. **How do you test deadlines without waiting ten seconds?** Room tests inject a controllable monotonic clock and advance directly to an event boundary. The real-socket suite separately covers transport behavior such as heartbeat detection. [Room tests](../backend/tests/unit/test_room.py) · [Live tests](../backend/tests/integration/test_live.py)
3. **Which bug shows your debugging process?** The countdown originally started when each browser received a three-second message. Adding controlled delay to either side reproduced mismatched digits. I moved the countdown to a shared server deadline and added a live readiness check to protect the opening serve. The progression and results are in the dated handoff. [P3.11 evidence](project/HANDOFF.md#implementation-evidence)
4. **How did you verify a missed block?** One simulation test reproduced a glancing puck crossing between sampled positions. A browser replay reproduced a paddle preview getting ahead of the confirmed position. Swept contact checks addressed the physics case, and limiting preview near the puck addressed the visual case. [P3.9 evidence](project/HANDOFF.md#implementation-evidence)
5. **What did the benchmark show?** On 2027-01-02, [30 Hz hockey](benchmarks/2027-01-02-hockey.md) held 25 pairs with p95 acknowledgement below 50 ms on one local worker. On Windows loopback on 2026-12-30, the original 10 Hz Grid Duel workload met its targets at 10 requested pairs in three five-minute trials. Exact-ack p95 was 110–125 ms at that tier. Across all tested tiers the driver checked 3,100 completed rounds with zero divergent shared revisions or contradictory results. [Benchmark report](benchmarks/2026-12-30-loopback.md)
6. **How many hosted air hockey players does it support?** That capacity is unmeasured. Both the 30 Hz hockey and 10 Hz Grid Duel reports used a single local machine. Hosted CPU availability and network paths differ. The configured room limit is a resource bound.
7. **What did the human playtest establish?** The owner confirmed the startup fix on the hosted build and waived the detailed match record. Automated browser results have their own evidence. A specific two-person score, final tick or device latency needs a recorded session. [Verification history](project/HANDOFF.md)

### Deployment and scaling

1. **How is it deployed?** The Render Blueprint starts Uvicorn with one worker and one instance. FastAPI serves the page and its WebSocket from the same site. Render checks `/healthz` for readiness. A manual redeploy restarts the process and ends active rooms. [Render guide](guides/RENDER.md)
2. **Why does adding a second worker break room lookup?** Each worker has its own Python memory. If A creates a room on worker 1 and B joins through worker 2, worker 2 has no mapping for that invite. Every connection for a room needs to reach the same owner process.
3. **Why is there no database?** This release is built around guest matches and immediate rematches. In-memory state is enough to serve that lifecycle. Persistent match history or cross-restart recovery would add a storage requirement. [Storage decision](adr/006-storage.md)
4. **What would you watch in production?** Tick lateness, step and serialization time, room counts by phase, connection errors and snapshot replacements would show whether physics, scheduling, slow sockets or room retention are limiting the service. The current metrics endpoint is local and hidden on Render.
5. **What would you do first to scale?** Compare actual demand with repeated hockey trials under representative network conditions. If one process is insufficient, route all operations for each room to one owner process. A directory can track owners. Surviving an owner crash would also require a way to recover game state. [Scaling decision](adr/007-scale.md)
6. **What was the main trade-off?** One owner and full snapshots make the game straightforward to reason about, test and recover after a network drop. All rooms still share a process, and each tick sends the full rink. Those costs matter when measuring capacity or designing restart recovery.
7. **How would you investigate a lag report?** Identify the devices, network and affected layer. Compare local movement and acknowledgement timing first, then look at the server's tick lateness, step time and first blocked send. Reproduce the symptom under controlled delay and run the same test after a fix. [Observability](architecture/REFERENCE.md#observability)

## Engineering journal

For each important issue, add a short entry with date and task, observed symptom, smallest reproduction, explanation, alternatives, selected fix, regression test or run link, before/after evidence and remaining limitation. Distinguish a design exercise from a bug actually seen. If no optimization was justified, explain why the baseline was sufficient.

### 2026-12-31 · P8 · Where does React fit in a real-time game?

React renders when a player-facing value changes, such as a score or connection status. The rink takes snapshots directly from the session and draws on animation frames. The app uses refs for the canvas, countdown, tick and timing output, keeping their updates independent of component renders. Both clients still agree on results because the Python room owns the game. [React decision](adr/010-react-client.md)

### 2026-12-30 · P5 · What limits this workload?

The loopback driver found zero disagreements in 3,100 completed rounds. The ten-pair runs averaged about four moving rooms as others counted down. Roughly 59 finished rooms remained in the registry because the server keeps each result for 30 seconds. The peak was 70 of 100 slots while the server used under 10% of one logical core. Explain why a fixed number of rematching pairs produces an occupancy limit under this workload, and why one tested tier gives a bounded capacity claim. [Loopback baseline](benchmarks/2026-12-30-loopback.md)

### 2026-12-30 · P4 · When does recovery time start?

Pausing a live client's reads left its connection silent until the server's heartbeat timed out. The surviving player then received a pause snapshot with a fresh grace window. In the blocked-send test, the slow socket held one in-flight snapshot and one queued snapshot while a second room advanced. These checks exercise local transport and task behavior. Phase 5 measures how recovery behaves under load. [Live tests](../backend/tests/integration/test_live.py) · [Pressure tests](../backend/tests/integration/test_pressure.py)

### 2026-12-30 · P3 · What does the browser decide?

An apparent missed block has two reproducible causes. A grazing shot can enter and leave the contact circle between physics samples. Subtracting the paddle motion makes the circle stationary so we can solve for the first contact along a line. Separately, a phone can preview a late swipe before the server receives it. The preview now shrinks near the puck. A stalled feed restores confirmed positions. Compare draw rate and target acknowledgement time using Stats. The latter includes server scheduling and network travel. [Air hockey decision](adr/009-air-hockey.md)

In the original Grid Duel browser, the client sent a direction and sequence number and drew the next server snapshot. It can animate the countdown locally, but only the server advances the phase or board. In the browser tests, a stopped stream left the board fixed, and both players drew the same board at the end of a live match. Keyboard automation verified the UI and protocol path. The human playtest adds evidence about interaction on two independently focused devices. [Browser tests](../frontend/tests/browser/browser.test.js) · [Two-device guide](guides/TWO_DEVICE_DEMO.md)

The original phone arrows reused the keyboard's turn sender. During countdown the buttons are disabled. In a live test an emulated phone sent one turn after a tap, the server acknowledged it, and both clients drew the same final board. The client and server use the same protocol for both input methods. [Browser tests](../frontend/tests/browser/browser.test.js)

Both seats must vote to rematch. The same owner keeps their invite and bindings, creates a new match UUID and resets the board and turn sequences. Each turn after a rematch names its round so an older turn cannot steer the new board. The baseline driver still measures fresh rooms per round. [Rematch decision](adr/008-rematch.md) · [Room tests](../backend/tests/unit/test_room.py)

### 2026-12-30 · P2 · Who can change the board?

Each WebSocket delivers its messages in order. Two sockets still race to affect the room. The owner checks the monotonic deadline before applying each queued command, so an exact-boundary turn goes to the next tick. One owner serializes admission, movement and disconnect decisions. Per-room locks would still require the same deadline and ordering rules. [Room tests](../backend/tests/unit/test_room.py) · [Ownership decision](adr/004-ownership.md)

Each socket writer has one replaceable pending snapshot. The room stays free to advance even when a write is in progress. Each snapshot contains the full board, so a client can skip intermediate revisions. The trade-off is that the client may miss an exact acknowledgement and transport buffers still consume memory. The live tests compare matching revisions and final outcomes across two matches, with opposite winners as an isolation check. They establish correctness on loopback. Phase 5 measures performance. [Live tests](../backend/tests/integration/test_live.py)

### 2026-12-30 · P1 · Who gets the empty square?

Put A at (4,5) heading east and B at (6,5) heading west. Updating A's trail before evaluating B would give A the square at (5,5). The [rules](../backend/app/game.py) calculate both destinations first, then check them against each other and the same frozen set of occupied cells. Both players crash and the middle cell remains empty. Swapping seats in the [test](../backend/tests/unit/test_game.py) produces the same draw.

Each call consumes a board and the turns selected for that tick. Replaying those turns reproduces the board without a clock or network. Copying the occupied set each tick costs time and memory proportional to its size. The 651-cell board bounds that cost and lets us preserve previous states for tests. Performance under concurrent matches remains unmeasured. The room will still need to decide which turns arrived before the deadline.

### 2026-12-30 · P3.10 · Why did the opening goal feel unavoidable?

An offline replay with no inputs reproduced the goal on tick 25. The opening angle missed the starting paddle, so network tuning alone could never correct it. Reusing the server's serve timer lets both seats move for 30 ticks before launch. The slower shot now rebounds on tick 58 with an idle defender. Moving out of position can still concede a goal. [Opening test](../backend/tests/unit/test_hockey.py)

### 2026-12-30 · P3.11 · Why did two countdowns start at different times?

Both browsers received a three-second duration, but each started counting on receipt. A delay on either connection shifted its entire countdown. The room now waits for the screens, estimates each delivery delay and sends fresh time remaining from one deadline. A separate check during live play protects the opening serve if one stream stalls. Half a round trip is an estimate because uploads and downloads can take different times. [Startup tests](../frontend/tests/browser/browser.test.js)

### 2026-12-30 · P0 · When is the server ready?

Importing `app.main` constructs the FastAPI application. Uvicorn then sends ASGI lifespan events. Startup runs the code before `yield`, which enables readiness. Shutdown resumes execution and the `finally` block clears it. Using `with TestClient(app)` exercises both events. A request through the test client before entering the context returned 503. Inside the context it returned 200, and the readiness flag was false after exit. A live server normally waits for startup before serving traffic.

The flag belongs to one application instance. Each Uvicorn worker is a separate process with its own memory. When rooms exist, another worker would have its own registry and could miss a room created by the first. The [one-worker choice](adr/002-runtime.md) keeps ownership simple. Readiness alone says nothing about gameplay correctness or capacity. See [verification evidence](project/HANDOFF.md#implementation-evidence).

## Measuring the current game

[Hockey trials](benchmarks/2027-01-02-hockey.md) separate connected pairs from rooms in play. At 25 pairs, roughly three rooms were counting down on average. Always give the exact-ack coverage alongside latency. Otherwise missing inputs can make a slow system look fast.

The [compression experiment](benchmarks/2027-01-02-hockey.md#compression-experiment) showed a repeatable memory difference and inconsistent CPU changes. Name the primary metric before running a comparison. Counting uncompressed JSON bytes cannot settle a bandwidth question.

A valid target can disappear when a newer one arrives before physics. The room records this in `targets_replaced`. If it did get consumed, the next snapshot can still replace an unsent one. Trace the [single movement](guides/TESTING.md#p11-single-movement) before interpreting timing buckets.

In the [pressure test](guides/TESTING.md#p12-failure-and-recovery), a slow socket occupies its writer and one pending snapshot. The room keeps simulating. A second room advances to tick 5 and acknowledges sequence 5 while the first pauses. This demonstrates isolation under a blocked send. CPU-bound code on the shared event loop could still delay every room.
