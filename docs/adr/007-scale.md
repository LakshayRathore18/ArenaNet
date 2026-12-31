# 007 · Scale by evidence and preserve ownership

**Adopted in Phase 5 · 2026-12-30** · [Measurement plan](../guides/TESTING.md) · [Matching service study](../architecture/RESEARCH.md#source-audit)

**Problem.** Multiplying workers on the same port can send a join to a process with no knowledge of that invite. There is no current evidence that the demo needs more than one process.

**Choice.** Keep one owner process. Use local aggregate metrics, structured events, process sampling and a separate client driver. Compare deadline and acknowledgement tails with offered load. Keep a small reproducible report. No always-on dashboard, broker or shared cache is required.

**Alternatives.** Browser affinity alone routes one browser and can separate the pair. Shared Redis or Valkey keys could locate owners later but concurrent writes to a shared board still need serialization. [Valkey Pub/Sub](https://valkey.io/topics/pubsub/) can lose notifications. A durable broker introduces retries, ordering and lag for inputs whose value expires quickly. Kubernetes restarts processes without reconstructing their rooms. A distributed database has no current storage workload to justify it.

**Consequences.** Few moving parts and a clear failure boundary. A single host has finite CPU and memory. Process metrics reset on restart. Local counters lack long-term alerting. A two-human test gives no population estimate.

**Revisit** only with a stated demand above repeated measured capacity after profiling and retesting the simplest fix. For example, if independent rooms saturate one loop while spare cores exist, try two room owners on one machine first. Route both sockets and reconnects by room code, track owner address and generation with expiry, and reject stale owners. Drain existing games before replacing a worker. A directory outage should refuse uncertain joins while existing connections continue. Test lost owner, stale lease and split routing. Add a shared directory only when routing needs it. Move to multiple hosts for demonstrated host limits or an explicit availability objective. Add metrics scraping if repeated runs or multiple owners need aggregation.
