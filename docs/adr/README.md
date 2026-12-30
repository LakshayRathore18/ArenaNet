# Architecture decision records

The owner adopted [002](002-runtime.md) in Phase 0 and [001](001-game.md) in Phase 1. Phase 2 adopts [003](003-wire.md), [004](004-ownership.md) and the admission portion of [005](005-sessions.md). Phase 4 adopts socket replacement and reconnect in [005](005-sessions.md). Phase 5 adopts evidence-based scaling in [007](007-scale.md). [Source audit](../RESEARCH.md) · [System contract](../../ARCHITECTURE.md) · [Progress](../../TODO.md)

| Record | Question | Evidence that could change it |
|---|---|---|
| [001](001-game.md) | What makes timing and fairness visible? | Human playtest and deterministic fixtures |
| [002](002-runtime.md) | Which language, framework and deployment model? | Profiles of simulation, serialization and scheduling |
| [003](003-wire.md) | Which transport and synchronization scheme? | Input latency, stutter, bytes per tick |
| [004](004-ownership.md) | How do rooms handle concurrent input and slow clients? | Races, deadline misses and writer pressure |
| [005](005-sessions.md) | How do players meet, authenticate and recover? | Join failures, recovery drills and threat model |
| [006](006-storage.md) | What needs to survive a restart? | Demand for history and acceptable result loss |
| [007](007-scale.md) | When should we add infrastructure? | Repeated capacity limit and demonstrated demand |
| [008](008-rematch.md) | How do two players start another round? | Human playtest and demand for previous results |
| [009](009-air-hockey.md) | How can a phone control real-time air hockey? | Local response, server acknowledgements and two-device play |

For a new record, use the next unused number and a short title. Include status and date, problem and constraints, considered alternatives, choice and rationale, reasons to reject each alternative, benefits, costs and scaling limits, evidence links and an observable reconsideration condition. Record who approved it and when. If a choice changes after acceptance, retain the old record, mark it superseded and cross-link its successor. Update the contract, task dependencies and tests together. Routine refactors need no ADR.
