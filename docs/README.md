# ArenaNet documentation

[Play the hosted game](https://arenanet.onrender.com/) · [Project home](../README.md) · [Local setup](../README.md#run-locally)

## Choose a starting point

| I want to… | Read |
| --- | --- |
| Play with a friend | [Browser controls](../README.md#play-in-the-browser) or [two devices on a private network](guides/TWO_DEVICE_DEMO.md) |
| Understand the backend | [How one room runs a match](architecture/README.md) |
| Check a message or timeout | [Protocol, physics and timing reference](architecture/REFERENCE.md) |
| Run tests or replay a shot | [Developer guide](guides/DEVELOPMENT.md) and [test scenarios](TESTING.md) |
| Deploy or update the game | [Render guide](guides/RENDER.md) |
| Explain a design choice | [Decision records](adr/README.md) and [research notes](architecture/RESEARCH.md) |
| Review performance evidence | [Dated loopback results](benchmarks/2026-12-30-loopback.md) |
| Rehearse a walkthrough | [Demo script and interview questions](project/INTERVIEW.md) |

## Which game is this?

**Air hockey** is the game at [arenanet.onrender.com](https://arenanet.onrender.com/). The browser requests `hockey` when opening a room. Its server aims for 30 updates per second and the first player to five goals wins.

**Grid Duel** is the original rules engine, retained for compatibility and reproducible tests. The load generator uses that game at 10 updates per second. Its local benchmark cannot tell you how many people can play hosted air hockey.

## Maintaining the repository

[Task tracker](../TODO.md) · [Roadmap](project/ROADMAP.md) · [Handoff and run history](project/HANDOFF.md) · [Working instructions](../AGENTS.md)

Start with the tracker for current work. The handoff records what ran and when. Older entries keep the filenames and commands used at the time.
