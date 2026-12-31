# 004 · One writer of game state per room

**Adopted in Phase 2 · 2026-12-30** · [Scheduling contract](../architecture/REFERENCE.md#scheduling-and-pressure) · [Room loop study](../architecture/RESEARCH.md#source-audit)

Phase 2 identifies each connection by its outbox. Phase 4 adds generation checks when a token can replace a connection. [Room tests](../../backend/tests/unit/test_room.py) · [Registry tests](../../backend/tests/unit/test_registry.py)

**Problem.** A join, expiry, turn and network failure can all become ready between two ticks. Waiting for a stalled socket can distort an unrelated match.

**Choice.** The registry allocates a room without yielding. One asyncio task owns that room and processes a bounded queue. Compare monotonic deadlines before applying queued work. Consume one latest eligible direction per seat on a step. Compare both moves against the old board. A dedicated writer per socket sends private admission first and then the newest whole state. Disconnects must reach the owner or observe its termination. Use connection generations to ignore obsolete work.

**Alternatives.** Direct mutations from handlers spread invariants across awaits. A global lock serializes unrelated rooms. Per-room locks still require a timing and ordering policy. One global tick loop couples unrelated lifecycles. An OS thread per socket adds coordination and resource cost. Waiting for a list of sends inside a tick lets one reader delay both. Unbounded queues turn slow clients into growing memory use.

**Consequences.** Tests can drive the owner with a fake clock. Two legal messages received on different sides of a deadline may affect different ticks. This is deterministic given server processing order, with no guarantee of equal network delay. Intermediate turns and pending pictures can be superseded. One event loop still shares CPU. Transport buffering continues beyond our queue.

**Revisit** on sustained lateness, queue pressure or sender timeouts. Compare owner work, encoder time, event-loop delay and per-client backlog before changing concurrency. A saturated owner and a single slow peer call for different fixes.
