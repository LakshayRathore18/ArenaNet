# 009 · Air hockey on a phone and laptop

**Adopted for P3.7 · 2026-12-30** · The owner reported lag and slow synchronization on a phone and selected drag-controlled air hockey, first to five. This supersedes [001](001-game.md) for browser play and the snapshot-only drawing rule in [003](003-wire.md).

**Evidence and alternatives.** Grid Duel accepts input on click and displays discrete 100 ms steps. Its [loopback baseline](../benchmarks/2026-12-30-loopback.md) measures the earlier game. Wi-Fi delay on the owner's phone is unknown. Smoothing the grid alone would retain its abrupt crashes. A tap race or turn-based board would lose continuous paddle control.

**Choice.** Use a 30 Hz authoritative rink with four collision substeps per tick, full replaceable snapshots and the existing room, reconnect and rematch paths. Send bounded paddle targets. Preview the local paddle at display cadence and interpolate recent server positions for the opponent and puck. Stop preview on stale data. Both players defend the near goal. The server alone decides hits and goals. Preserve the original v1 messages for existing clients and benchmarks. The browser explicitly requests hockey on admission.

**Costs and review.** More frequent snapshots cost CPU and bandwidth. Local preview can disagree briefly with a server hit. Compare input to local draw and acknowledged position, test a stalled stream and compare both terminal states. Revisit if the two-device check shows persistent correction jumps, missed hits or room overruns. [Verification](../TESTING.md#browser-checks)

## P3.9 amendment · Adopted 2026-12-30

The owner reported occasional pass-throughs on Render. A 900-unit/s shot offset by 45.9 units crossed inside the 46-unit contact distance between samples. Separately, delaying a target two ticks put the preview directly over the puck while the server recorded a miss. Neither replay identifies the cause of a particular hosted shot.

Sweep relative motion for first contact within each existing substep. Keep the tick rate, speed limits and server ownership. On the client, interpolate the three bodies together and limit local preview by the remaining gap to the puck. This trades some visible lead near impact for a more accurate block. Adapt smoothing within a bounded window and allow short interruptions up to 250 ms before suspending controls. A 200 ms simulated stream previously disabled input between updates. Measure the actual target-to-acknowledgement interval and draw rate on demand without additional network messages.

## P3.10 amendment · Adopted 2026-12-30

The owner reported a goal immediately after the countdown. With both paddles untouched, the previous opening vector (82, 420) missed the paddle and scored on tick 25. For a fresh room or rematch, reuse the server's serve hold for 30 ticks of paddle control, then launch at (22, 240) toward the starting paddle. Keep the three-second countdown, normal post-goal serves and wire format. A centered player gets a return without reacting instantly. Moving away can still concede a goal.
