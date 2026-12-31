# 003 · WebSocket input and complete snapshots

[009](009-air-hockey.md) supersedes the direction and rendering choices for the browser game.

**Adopted in Phase 2 · 2026-12-30** · [Wire contract](../architecture/REFERENCE.md#wire-contract) · [Transport research](../architecture/RESEARCH.md#engineering-evidence-and-its-limits)

Phase 2 uses Uvicorn's legacy WebSocket backend because the pinned implementation supports both message size and receive queue limits. Uvicorn has deprecated this backend. Reverify transport bounds before upgrading or selecting a different backend. [Uvicorn settings](https://uvicorn.dev/settings/#implementation) · [Live tests](../../backend/tests/integration/test_live.py)

**Problem.** Browsers need prompt server updates even if neither player presses a key. After a slow frame or reconnect the client must know which state to trust.

**Choice.** Use one same-origin WebSocket per player and versioned text JSON. Send direction intent and a monotone sequence. Return each full board with match ID, revision, tick and per-seat acknowledgements. Revisions also order events like pause that leave the tick unchanged. Draw the latest accepted picture. Server state is authoritative.

**Alternatives.** HTTP polling adds requests and discovery delay. Server-sent events plus POST need two paths. WebSocket already supplies message framing over TCP. Raw TCP or UDP would require a native client or another browser bridge. WebTransport datagrams or WebRTC data channels add setup and decisions about loss and order. Peer authority would let one player decide collisions. Deterministic peer lockstep can stall on missing input. Deltas require a shared base and resynchronization. Prediction needs correction logic when a predicted turn collides. Interpolation smooths motion at the cost of added delay.

**Consequences.** Full JSON is inspectable and every snapshot stands alone. A missing intermediate display update is tolerable. TCP loss can stall later data, and complete boards cost more as trails grow. At the limit just 402 cells are occupied. Estimate payload egress as mean serialized snapshot bytes × active recipients × actual send rate. Record control traffic and compression separately.

**Revisit** if byte counts or encoding profiles dominate. Try a compact board representation first. Test interpolation only for observed visual stutter and compare input-to-draw delay. Reconsider transport if controlled loss trials show unacceptable ordered-stream stalls despite bounded writes.
