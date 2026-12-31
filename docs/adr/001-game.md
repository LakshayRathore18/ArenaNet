# 001 · A simultaneous grid duel

Superseded for browser play by [009](009-air-hockey.md). These rules still describe the original v1 workload.

**Accepted for Phase 1 game rules** · Owner authorization on 2026-12-30 · [Game contract](../architecture/REFERENCE.md#deterministic-rules)

**Problem.** The demo needs genuine time pressure, a decision two clients might disagree about and a result an interviewer can verify. A solo developer should be able to test it without rendering.

**Choice.** Put two moving heads on a finite grid. Each leaves a trail. Both destinations are computed before either move changes occupancy. A contest for the same cell gives a draw regardless of socket order. Keep one short round per room, one server clock, integer coordinates and a plain JavaScript Canvas. Start at ten steps per second. Keep all rules in one pure Python module.

**Alternatives.** A turn-based board would underexercise timing. A continuous paddle rally introduces ball tunneling and interpolation. A shooter adds aim, hits, client prediction and map work. A game engine or SPA build system adds another toolchain for a screen that can be drawn from a list of cells.

**Consequences.** A reproducible list of turns can settle disputes. Short rounds make a second attempt easy. Movement is visibly discrete and a first-time player can crash in 2.8 seconds. Two new blocked cells per safe step plus two initial cells means at most 324 safe steps on 651 cells. A 200-step draw is feasible. [Test fixtures](../guides/TESTING.md#deterministic-fixtures) cover it. Bigger worlds would increase snapshot size and client drawing cost.

**Revisit** if both human testers repeatedly lose before steering. Try a slower cadence or clearer countdown prompt first, document the change and rerun timing tests. Only add game features that expose a new backend requirement.
