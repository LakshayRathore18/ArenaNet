# Interview rehearsal

The engineering journal records verified work. The demo includes browser play and reconnection, with a measured Windows loopback baseline for the original Grid Duel workload. [Baseline](../benchmarks/2026-12-30-loopback.md)

## Opening

“Each player sees their own goal at the bottom. Both can move at the same time. The tricky part is getting one fair result when the two screens receive updates at different times. I used one server task per room to decide the physics, then let each browser animate the result.”

[Show the room diagram](../architecture/README.md) and trace a drag from the phone to the laptop. The [paired screenshots](../../README.md#one-match-two-views) show the same tick from both seats.

## Four-minute demo

| Time | What to show | Point to explain |
|---|---|---|
| 0:00–0:45 | Start the documented one-worker command. Show health and invite a second person from another device. | HTTP serves the page. The socket binds a private player seat. The invite finds a room. |
| 0:45–1:30 | Both drag a paddle. Compare the score and final tick. | Each browser previews its own movement. The room settles contacts and goals for both players. |
| 1:30–2:15 | Both choose Rematch. Reload during play. Show the pause and same seat continuing. | Detection, grace period, complete snapshot and obsolete socket cleanup are distinct concerns. |
| 2:15–3:00 | Show a healthy second room during a delayed send test. Explain what a process restart loses. | Independent room ownership and bounded writers limit the effect of slow peers. All rooms still share one CPU scheduling loop. |
| 3:00–4:00 | Show one dated benchmark, a failure trace and a limitation. | Explain why a dropped connection can recover while restarting the server clears the room. |

Rehearse in advance on the same private network. Keep a labeled recording of a real two-person run if available. If the network fails, disclose the fallback and show the deterministic fixture and recorded evidence. Never count a bot as a human opponent.

## Questions to answer from the design

- **Why only one Render instance?** The invite registry and each running room live in one Python process. A second worker could receive a join for an invite held by the first. A healthy HTTP check alone cannot prove that both sockets reached the same room. Verify a real create and join after deployment.
- **What does “synchronized” mean?** Both clients that receive a given match and revision see identical public state. They can draw it at different times. Revisions advance on a pause even when the game tick stands still.
- **What if both players move at once?** The room consumes the latest eligible paddle target for each seat at a deadline. Two targets processed across the boundary can apply on different ticks. The server cannot know that two physical keypresses were simultaneous.
- **Why can steering feel delayed on localhost?** An input just after a tick can wait nearly 33 ms in air hockey or 100 ms in the original grid workload before the next step, plus scheduling, transport and rendering. A socket ping omits most of that path. Compare exact acknowledgements and browser draw samples.
- **How can an old socket disconnect a new one?** Suppose connection 4 resumes as 5. The cleanup for 4 runs late. If it clears the seat by ID alone, 5 loses control. Check the generation on both input and cleanup. Demonstrate the regression test.
- **How does the game fail?** Transport detection comes first, then the room starts the seat's grace window. A paused room has a separate cumulative budget. Resume restores the consumed sequence and full board. The previous connection's outbox no longer matches either seat, so its queued input and cleanup cannot affect the new binding. Restart discards live state.
- **Why FastAPI over C++?** Trace a single Python turn and explain the integration cost saved. Show the measured share of time in simulation before proposing a different runtime. See [runtime decision](../adr/002-runtime.md).
- **What breaks with more workers?** A join or resume can reach the wrong registry. Route a whole room to one owner and define what happens when that owner disappears. See [scaling decision](../adr/007-scale.md).
- **How many players does it support?** Give only measured tiers, achieved active pairs, duration, hardware, p95, failure counts and limitations. A local pair driver cannot establish internet capacity or active users.

## Engineering journal

For each important issue, add a short entry with date and task, observed symptom, smallest reproduction, explanation, alternatives, selected fix, regression test or run link, before/after evidence and remaining limitation. Distinguish a design exercise from a bug actually seen. If no optimization was justified, explain why the baseline was sufficient.

### 2026-12-30 · P5 · What limits this workload?

The loopback driver found zero disagreements in 3,100 completed rounds. The ten-pair runs averaged about four moving rooms as others counted down. Roughly 59 finished rooms remained in the registry because the server keeps each result for 30 seconds. The peak was 70 of 100 slots while the server used under 10% of one logical core. Explain why a fixed number of rematching pairs produces an occupancy limit under this workload, and why one tested tier gives a bounded capacity claim. [Loopback baseline](../benchmarks/2026-12-30-loopback.md)

### 2026-12-30 · P4 · When does recovery time start?

Pausing a live client's reads left its connection silent until the server's heartbeat timed out. The surviving player then received a pause snapshot with a fresh grace window. In the blocked-send test, the slow socket held one in-flight snapshot and one queued snapshot while a second room advanced. These checks exercise local transport and task behavior. Phase 5 measures how recovery behaves under load. [Live tests](../../tests/integration/test_live.py) · [Pressure tests](../../tests/integration/test_pressure.py)

### 2026-12-30 · P3 · What does the browser decide?

An apparent missed block has two reproducible causes. A grazing shot can enter and leave the contact circle between physics samples. Subtracting the paddle motion makes the circle stationary so we can solve for the first contact along a line. Separately, a phone can preview a late swipe before the server receives it. The preview now shrinks near the puck. A stalled feed restores confirmed positions. Compare draw rate and target acknowledgement time using Stats. The latter includes server scheduling and network travel. [Air hockey decision](../adr/009-air-hockey.md)

In the original Grid Duel browser, the client sent a direction and sequence number and drew the next server snapshot. It can animate the countdown locally, but only the server advances the phase or board. In the browser tests, a stopped stream left the board fixed, and both players drew the same board at the end of a live match. Keyboard automation verified the UI and protocol path. The human playtest adds evidence about interaction on two independently focused devices. [Browser tests](../../tests/browser/browser.test.js) · [Two-device guide](../guides/TWO_DEVICE_DEMO.md)

The original phone arrows reused the keyboard's turn sender. During countdown the buttons are disabled. In a live test an emulated phone sent one turn after a tap, the server acknowledged it, and both clients drew the same final board. The client and server use the same protocol for both input methods. [Browser tests](../../tests/browser/browser.test.js)

Both seats must vote to rematch. The same owner keeps their invite and bindings, creates a new match UUID and resets the board and turn sequences. Each turn after a rematch names its round so an older turn cannot steer the new board. The baseline driver still measures fresh rooms per round. [Rematch decision](../adr/008-rematch.md) · [Room tests](../../tests/unit/test_room.py)

### 2026-12-30 · P2 · Who can change the board?

Each WebSocket delivers its messages in order. Two sockets still race to affect the room. The owner checks the monotonic deadline before applying each queued command, so an exact-boundary turn goes to the next tick. One owner serializes admission, movement and disconnect decisions. Per-room locks would still require the same deadline and ordering rules. [Room tests](../../tests/unit/test_room.py) · [Ownership decision](../adr/004-ownership.md)

Each socket writer has one replaceable pending snapshot. The room stays free to advance even when a write is in progress. Each snapshot contains the full board, so a client can skip intermediate revisions. The trade-off is that the client may miss an exact acknowledgement and transport buffers still consume memory. The live tests compare matching revisions and final outcomes across two matches, with opposite winners as an isolation check. They establish correctness on loopback. Phase 5 measures performance. [Live tests](../../tests/integration/test_live.py)

### 2026-12-30 · P1 · Who gets the empty square?

Put A at (4,5) heading east and B at (6,5) heading west. Updating A's trail before evaluating B would give A the square at (5,5). The [rules](../../app/game.py) calculate both destinations first, then check them against each other and the same frozen set of occupied cells. Both players crash and the middle cell remains empty. Swapping seats in the [test](../../tests/unit/test_game.py) produces the same draw.

Each call consumes a board and the turns selected for that tick. Replaying those turns reproduces the board without a clock or network. Copying the occupied set each tick costs time and memory proportional to its size. The 651-cell board bounds that cost and lets us preserve previous states for tests. Performance under concurrent matches remains unmeasured. The room will still need to decide which turns arrived before the deadline.

### 2026-12-30 · P3.10 · Why did the opening goal feel unavoidable?

An offline replay with no inputs reproduced the goal on tick 25. The opening angle missed the starting paddle, so network tuning alone could never correct it. Reusing the server's serve timer lets both seats move for 30 ticks before launch. The slower shot now rebounds on tick 58 with an idle defender. Moving out of position can still concede a goal. [Opening test](../../tests/unit/test_hockey.py)

### 2026-12-30 · P3.11 · Why did two countdowns start at different times?

Both browsers received a three-second duration, but each started counting on receipt. A delay on either connection shifted its entire countdown. The room now waits for the screens, estimates each delivery delay and sends fresh time remaining from one deadline. A separate check during live play protects the opening serve if one stream stalls. Half a round trip is an estimate because uploads and downloads can take different times. [Startup tests](../../tests/browser/browser.test.js)

### 2026-12-30 · P0 · When is the server ready?

Importing `app.main` constructs the FastAPI application. Uvicorn then sends ASGI lifespan events. Startup runs the code before `yield`, which enables readiness. Shutdown resumes execution and the `finally` block clears it. Using `with TestClient(app)` exercises both events. A request through the test client before entering the context returned 503. Inside the context it returned 200, and the readiness flag was false after exit. A live server normally waits for startup before serving traffic.

The flag belongs to one application instance. Each Uvicorn worker is a separate process with its own memory. When rooms exist, another worker would have its own registry and could miss a room created by the first. The [one-worker choice](../adr/002-runtime.md) keeps ownership simple. Readiness alone says nothing about gameplay correctness or capacity. See [verification evidence](HANDOFF.md#implementation-evidence).
