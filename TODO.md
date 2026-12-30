# ArenaNet | Implementation tracker

The owner authorized work through Phase 3. This file alone tracks task status. See the [roadmap](docs/ROADMAP.md) for task instructions and phase gates and [handoff](docs/HANDOFF.md) for evidence.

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

## P4 · Recovery and bounded failure

| ID | Status | Task |
| --- | --- | --- |
| P4.1 | TODO | Implement grace and expiry |
| P4.2 | TODO | Fence replaced sockets |
| P4.3 | TODO | Recover in the browser |
| P4.4 | TODO | Test overload and cleanup |

## P5 · Measurements

| ID | Status | Task |
| --- | --- | --- |
| P5.1 | TODO | Instrument the server |
| P5.2 | TODO | Build the load driver |
| P5.3 | TODO | Run and publish the baseline |
| P5.4 | TODO | Evaluate one bottleneck |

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
