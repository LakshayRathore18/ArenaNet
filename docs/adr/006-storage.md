# 006 · Keep guest matches in memory

**Adopted by the owner on 2026-12-30** · [Storage contract](../architecture/REFERENCE.md#storage-and-growth)

**Problem.** Two guests need to play, recover a dropped connection and request a rematch in the same room. They have no requirement to look up previous results.

**Choice.** Keep rooms, seat credentials, game state and results in the server process. Skip the database and results writer for this release.

**Alternatives.** SQLite is a good single-file option for a local history view. PostgreSQL earns the elective slot for explicit constraints, network failure drills and concurrent readers if history becomes shared. Plain logs are useful diagnostics but awkward for unique results. Persisting every tick adds I/O and retention cost. An event log or checkpoints require replay, versioning and restoration rules beyond the demo.

**Consequences.** The demo needs one server and no database setup. Guests can reconnect within the grace period while the room survives. A restart or redeploy clears rooms and scores. Once a room expires or a rematch begins, the server keeps no match history.

**Revisit** if every result must be recorded or a running game must survive failure. Define allowable data loss and restart time before choosing a durable handoff or checkpoint design. For simple local-only history, reconsider SQLite before adding a service.
