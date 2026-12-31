# 008 · Rematches in the same room

**Adopted for P3.6 · 2026-12-30** · [Session contract](../architecture/REFERENCE.md#session-lifecycle)

**Problem.** The owner reported that playing again on a laptop and phone required making another room and reentering its invite after every round.

**Choice.** Let both connected seats request a rematch of the finished match. Keep the same room owner, invite, connections and seat tokens. Allocate a fresh match UUID, board and turn sequence on the second vote. Retain the existing finished-room deadline until both votes arrive. The room owner validates votes against the current match and active connection. Clear a seat's vote on disconnect or replacement.

**Alternatives.** Starting on one player's request could take the other player away from the outcome before they see it. Creating and transferring both seats to another room adds admission, capacity and recovery races. Keeping one match UUID across rounds makes logs and optional durable results ambiguous.

**Consequences.** A pair can play several rounds using one room slot. Revisions increase across rounds, and snapshots of a rematch carry its predecessor UUID so a connected client can follow the transition. Turns after the first round must name their match UUID. The existing create-and-join benchmark still represents that workload. Verify the new path with fake-clock tests and a live keyboard-and-touch browser pair.

**Revisit** if players need older boards or results after starting another round. The live room only retains the current board.
