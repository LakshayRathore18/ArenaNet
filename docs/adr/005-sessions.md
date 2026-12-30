# 005 · Invite codes and temporary guest seats

**Invite and guest seats adopted in Phase 2. Recovery adopted in Phase 4 · 2026-12-30** · [Session rules](../../ARCHITECTURE.md#session-lifecycle) · [Examples of reconnect behavior](../RESEARCH.md#source-audit)

Phase 4 uses the private seat tokens issued at admission for resume, grace and replacement. Each binding has its own outbox, which the owner uses as the generation identifier when it processes delayed work.

**Problem.** Two people must find each other immediately. A player who refreshes should be able to reclaim their seat without allowing the other player to do so with the public code.

**Choice.** The invite selects the waiting room. The server privately issues an opaque credential per seat. Hold it in the tab for the room lifetime. Accept a valid resume even if the previous socket appears alive. Replace that binding, clear stale input and send full state. Bound the pause per absence and across the whole room. Only the first two seats can play.

**Alternatives.** A code alone cannot distinguish returning players. IP addresses may be shared or change. Accounts and JWTs add identity lifecycle and revocation questions for a one-round guest. Rotating on each resume limits replay but risks locking out a client that misses the replacement token. Waiting for a heartbeat before allowing replacement slows down refresh. Playing through a disconnect punishes an absent player. Indefinite pause ties up the opponent. Skill queues require a population and ratings.

**Consequences.** No login or matchmaking wait. Anyone knowing a waiting code can take the second seat. A copied token can displace its holder. An exact Origin check is a browser safeguard, never proof of identity. A crash loses credentials and the board. Detection time precedes the grace window. Keep this a trusted demo and follow [OWASP guidance](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html).

**Revisit** before public exposure, persistent accounts or ranked play. For genuine demand for strangers, start with an in-process FIFO ticket queue. Enforce one live ticket per guest, serialize cancel versus pair, expire disconnected tickets and hand successful pairs to the existing room creator. Test the cancellation race before adding ratings.
