# ArenaNet project tracker

[Live game](https://arenanet.onrender.com/) · [Roadmap](docs/project/ROADMAP.md) · [Verification history](docs/project/HANDOFF.md) · [Architecture](docs/README.md)

This is the only task status list. The release covers two human players, private invites, reconnects and rematches. Rooms live in memory. A computer opponent and persistent results are outside this release.

## P9–P13 · [Backend interview plan](docs/project/BACKEND-PLAN.md)

| ID | Status | Task |
| --- | --- | --- |
| P9.1 | DONE | Define the hockey workload and trial gates |
| P9.2 | DONE | Implement and validate hockey load, resource capture and reporting |
| P9.3 | DONE | Run the matrix and publish per-seed evidence |
| P10.1 | DONE | Compare a single change and document the decision |
| P11.1 | TODO | Trace target processing and separate replacement causes |
| P12.1 | TODO | Demonstrate isolation, recovery and repeated cleanup |
| P13.1 | TODO | Add CI, a performance chart and an interview demonstration |

## P8 · React frontend

| ID | Status | Task |
| --- | --- | --- |
| P8.1 | DONE | Migrate the existing client to React and verify gameplay through the production build |
| P8.2 | DONE | Separate frontend and backend source, tests and tooling and verify the repository entry points |

## P7 · Portfolio release

| ID | Status | Task |
| --- | --- | --- |
| P7.1 | DONE | Verify a fresh setup, gameplay, recovery and restart |
| P7.2 | DONE | Organize the repository, update the README and explain the game architecture |
| P7.3 | DONE | Check the release files and record evidence and limitations |
| P7.4 | DONE | Consolidate the project walkthrough and interview Q&A into two main documents |
| P7.5 | DONE | Explain WebSockets from scratch using ArenaNet and interview examples |

**Status key** · TODO, IN_PROGRESS, DONE or BLOCKED. DEFERRED records an explicit scope decision. P3.4 refers to a written record of the human match. The owner chose to skip that record, so automated checks remain separate.

## Earlier phases

### P0 · Reproducible local skeleton

| ID | Status | Task |
| --- | --- | --- |
| P0.1 | DONE | Create the Python project |
| P0.2 | DONE | Serve a local health check |
| P0.3 | DONE | Write and repeat the startup recipe |

### P1 · Rules without networking

| ID | Status | Task |
| --- | --- | --- |
| P1.1 | DONE | Model the starting board |
| P1.2 | DONE | Resolve simultaneous moves |
| P1.3 | DONE | Verify determinism and the limit |

### P2 · Networked rooms

| ID | Status | Task |
| --- | --- | --- |
| P2.1 | DONE | Define v1 contracts |
| P2.2 | DONE | Implement the room owner |
| P2.3 | DONE | Implement registry and admission |
| P2.4 | DONE | Connect the gateway |
| P2.5 | DONE | Exercise a live round |

### P3 · Human playable milestone

| ID | Status | Task |
| --- | --- | --- |
| P3.1 | DONE | Build the lobby |
| P3.2 | DONE | Render and steer |
| P3.3 | DONE | Prepare the two-device run |
| P3.4 | DEFERRED | Record device details and the human match result |
| P3.5 | DONE | Add phone steering controls |
| P3.6 | DONE | Rematch without a new room |
| P3.7 | DONE | Replace the browser game with first-to-five air hockey and improve phone response and sync |
| P3.8 | DONE | Prepare a free Render Blueprint and deployment guide for the two-device playtest |
| P3.9 | DONE | Catch glancing hits, reconcile mobile movement near the puck and show optional timing stats |
| P3.10 | DONE | Make the opening serve playable and add clear room and result pop-ups |
| P3.11 | DONE | Synchronize the countdown and protect the opening serve on a delayed connection |

### P4 · Recovery and bounded failure

| ID | Status | Task |
| --- | --- | --- |
| P4.1 | DONE | Implement grace and expiry |
| P4.2 | DONE | Fence replaced sockets |
| P4.3 | DONE | Recover in the browser |
| P4.4 | DONE | Test overload and cleanup |

### P5 · Measurements

| ID | Status | Task |
| --- | --- | --- |
| P5.1 | DONE | Instrument the server |
| P5.2 | DONE | Build the load driver |
| P5.3 | DONE | Run and publish the baseline |
| P5.4 | DONE | Evaluate one bottleneck |

### P6 · Elective durable results

| ID | Status | Task |
| --- | --- | --- |
| P6.1 | DEFERRED | Prepare optional storage |
| P6.2 | DEFERRED | Record terminal summaries |
| P6.3 | DEFERRED | Test database loss |
