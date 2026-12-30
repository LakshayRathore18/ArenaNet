# 006 · Memory for play, optional PostgreSQL for results

**Proposed, elective persistence** · [Storage contract](../../ARCHITECTURE.md#elective-storage-and-growth)

**Problem.** A match changes frequently. Only the final result has a clear long-term use today. A database outage should leave steering responsive.

**Choice.** Keep the board, tokens, room membership, pending turns, acknowledgements and timers in memory. Ship the playable baseline without a database. If P6 is selected, enqueue one immutable summary at completion. A separate async writer inserts into PostgreSQL with a unique match key and [conflict handling](https://www.postgresql.org/docs/current/sql-insert.html#SQL-ON-CONFLICT). Record failures and losses.

**Alternatives.** SQLite is a good single-file option for a local history view. PostgreSQL earns the elective slot for explicit constraints, network failure drills and concurrent readers if history becomes shared. Plain logs are useful diagnostics but awkward for unique results. Persisting every tick adds I/O and retention cost. An event log or checkpoints require replay, versioning and restoration rules beyond the demo.

**Consequences.** No database latency on the tick path. A committed row survives a server restart. A retry after an uncertain commit cannot create a second row for that ID. Bounded retries can still lose a result. A duplicate with different content signals a bug and should be detected in tests. This is best-effort delivery with deduplication. No live recovery guarantee follows.

**Revisit** if every result must be recorded or a running game must survive failure. Define allowable data loss and restart time before choosing a durable handoff or checkpoint design. For simple local-only history, reconsider SQLite before adding a service.
