# ArenaNet | Implementation tracker

The owner authorized work through Phase 5 and the playtest follow-ups P3.5–P3.11. This file alone tracks task status. See the [roadmap](docs/ROADMAP.md) for task instructions and phase gates and [handoff](docs/HANDOFF.md) for evidence.

Use TODO, IN_PROGRESS, DONE or BLOCKED. Record a blocker and next action in handoff. Use DEFERRED only for an explicitly skipped elective phase. Mark DONE only after verification. Human play requires human evidence.

## P0 · Reproducible local skeleton

| ID | Status | Task |
| --- | --- | --- |
| P0.1 | DONE | Create the Python project |
| P0.2 | DONE | Serve a local health check |
| P0.3 | DONE | Write and repeat the startup recipe |

## P1 · Rules without networking

| ID | Status | Task |
| --- | --- | --- |
| P1.1 | DONE | Model the starting board |
| P1.2 | DONE | Resolve simultaneous moves |
| P1.3 | DONE | Verify determinism and the limit |

## P2 · Networked rooms

| ID | Status | Task |
| --- | --- | --- |
| P2.1 | DONE | Define v1 contracts |
| P2.2 | DONE | Implement the room owner |
| P2.3 | DONE | Implement registry and admission |
| P2.4 | DONE | Connect the gateway |
| P2.5 | DONE | Exercise a live round |

## P3 · Human playable milestone

| ID | Status | Task |
| --- | --- | --- |
| P3.1 | DONE | Build the lobby |
| P3.2 | DONE | Render and steer |
| P3.3 | DONE | Prepare the two-device run |
| P3.4 | BLOCKED | Capture the human milestone |
| P3.5 | DONE | Add phone steering controls |
| P3.6 | DONE | Rematch without a new room |
| P3.7 | DONE | Replace the browser game with first-to-five air hockey and improve phone response and sync |
| P3.8 | DONE | Prepare a free Render Blueprint and deployment guide for the two-device playtest |
| P3.9 | DONE | Catch glancing hits, reconcile mobile movement near the puck and show optional timing stats |
| P3.10 | DONE | Make the opening serve playable and add clear room and result pop-ups |
| P3.11 | DONE | Synchronize the countdown and protect the opening serve on a delayed connection |

## P4 · Recovery and bounded failure

| ID | Status | Task |
| --- | --- | --- |
| P4.1 | DONE | Implement grace and expiry |
| P4.2 | DONE | Fence replaced sockets |
| P4.3 | DONE | Recover in the browser |
| P4.4 | DONE | Test overload and cleanup |

## P5 · Measurements

| ID | Status | Task |
| --- | --- | --- |
| P5.1 | DONE | Instrument the server |
| P5.2 | DONE | Build the load driver |
| P5.3 | DONE | Run and publish the baseline |
| P5.4 | DONE | Evaluate one bottleneck |

## P6 · Elective durable results

| ID | Status | Task |
| --- | --- | --- |
| P6.1 | TODO | Prepare optional storage |
| P6.2 | TODO | Record terminal summaries |
| P6.3 | TODO | Test database loss |

## P7 · Portfolio release

| ID | Status | Task |
| --- | --- | --- |
| P7.1 | TODO | Repeat from a fresh checkout |
| P7.2 | TODO | Reconcile documentation |
| P7.3 | TODO | Close the handoff |
