# Working on ArenaNet

ArenaNet is a two-player air hockey game and a small backend that a student can explain. Keep the demo usable on a phone and laptop. Prefer the smallest readable change that solves the requested problem.

## Start every session

1. Read the latest owner instruction, [handoff](docs/project/HANDOFF.md) and [tracker](TODO.md). Check the existing files, branch and working changes. Preserve unrelated work. Only initialize Git if requested or needed for an authorized workflow.
2. Implementation requires owner approval of the proposal. A clear instruction to start approves the stated scope. Record it once in the handoff, update stale proposal banners and mark adopted decisions. Do not ask again for recorded approval.
3. Find the requested task or the earliest eligible unfinished row. Read the [project walkthrough](docs/README.md), relevant [phase](docs/project/ROADMAP.md), [contract](docs/architecture/REFERENCE.md), [decision](docs/adr/README.md) and [test cases](docs/guides/TESTING.md). Verify prerequisites.
4. Use [TODO.md](TODO.md) as the only task status list. Mark one row IN_PROGRESS before editing. Complete one task unless a larger scope is requested. For a phase, repeat task by task to the exit criteria.
5. For blockers, record what failed, attempts and the smallest next action in the handoff. Mark BLOCKED and continue independent authorized work. Use DEFERRED only for explicit owner decisions. The owner skipped the P3.4 written match record and P6 database work. Keep automated evidence separate from human reports. Never invent play, approvals or test results.

## Where to change things

| Concern | Location |
| --- | --- |
| HTTP, WebSocket admission, validation and room lookup | [backend/app/](backend/app/) · main, gateway, protocol and registry |
| Timing, pauses, seat recovery and rematches | [backend/app/room.py](backend/app/room.py) |
| Air hockey physics | [backend/app/hockey.py](backend/app/hockey.py) |
| Original Grid Duel fixtures and load workload | [backend/app/game.py](backend/app/game.py) and [backend/tools/](backend/tools/) |
| Browser input, drawing, lobby and dialogs | [frontend/](frontend/) |
| Fast checks, connections and real browser behavior | [Unit](backend/tests/unit/), [integration](backend/tests/integration/) and [browser](frontend/tests/browser/) tests |
| Player and developer docs | [README](README.md), [guides](docs/guides/), [architecture](docs/README.md) and [assets](docs/assets/) |

## Engineering rules

- Use Python 3.12, one Uvicorn worker and one owner per room. Keep guest matches in memory. The owner chose two human players and no computer opponent. Avoid extra services, shared state, native extensions or speculative dependencies. Record material design changes and evidence in the [decision records](docs/adr/README.md) before building on them.
- Prefer plain functions, typed module boundaries, named constants with units and small data classes. Add abstractions for a real second use or concrete test boundary.
- Keep simulation pure and deterministic. Compare both moves against the same board. Inject monotonic time in room tests. Keep network, file and SQL waits outside the simulation and room owner. Bound queues and waits. Track, cancel and await background tasks on exit.
- Validate message version, shape, size, rate, phase, match and active connection. Keep credentials and private invites out of URLs, logs, screenshots, fixtures and metrics. Bind loopback by default. Preserve keyboard controls and visible status. Build the React client with Vite and serve its static output from FastAPI.
- Keep fast tests independent of external services. Cover success, invalid input and a failure path. Reproduce a defect with a failing test when practical. Prefer fake clocks and explicit synchronization over timed sleeps.

## Verify and hand off

Use the [setup instructions](README.md#run-locally) and run focused tests while editing. Run the following from the project environment at a phase boundary.

```sh
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
```

Run the [live, browser or benchmark checks](docs/guides/DEVELOPMENT.md) required by the task. Distinguish passed, failed and unrun checks. For documentation changes verify relative links, image privacy, diagrams and any new commands.

Document each change in the same task, including configuration and documentation work. Preserve earlier evidence. Mark DONE only when deliverables and checks are evidenced. Update the [handoff](docs/project/HANDOFF.md) with changed files, rationale, commands, results, limitations and the next eligible ID if one exists. Update the README for setup changes, the architecture reference for contract changes and [interview notes](docs/INTERVIEW.md) for lessons. Tie measured claims to dated evidence and identify the workload. Close a phase only when its exit evidence exists.

## Publish each completed phase

The owner authorized pushing each verified phase to https://github.com/LakshayRathore18/ArenaNet.git on main. Never publish or push outside the authorized scope. Include the phase number in the commit message. Review staged changes for unrelated files, secrets and generated artifacts. Include the tracker and handoff. Confirm the origin URL before pushing, never force-push, and verify that `git ls-remote origin refs/heads/main` matches `git rev-parse HEAD`. Report the commit link or document any blocker.

The [Render service](docs/guides/RENDER.md) deploys manually. A redeploy clears active rooms. Documentation and test moves do not require a deployment.
