# Working on ArenaNet

Build a local real-time multiplayer backend a student can explain and two people can play. Every change should help verify a backend behavior or make that demo usable. Prefer the smallest readable implementation that passes the current task.

## Start every session

1. Read the latest user instruction, [handoff](docs/HANDOFF.md) and [tracker](TODO.md). Inspect existing files and working changes. Preserve unrelated work. Only initialize Git if requested or needed for the authorized workflow. Never publish or push without authorization.
2. Implementation requires owner approval of the proposal. A clear instruction to start implementation is approval for the stated scope. Record it once in handoff, update stale proposal banners and mark adopted ADRs. Do not ask again when that authorization is already recorded. Keep elective storage undecided unless selected or deferred.
3. Find the requested task or resume the earliest eligible unfinished row. Read only its [phase](docs/ROADMAP.md), relevant [contract](ARCHITECTURE.md), decision record and [test cases](docs/TESTING.md). Read [overview](PROJECT_OVERVIEW.md) for context. Check that prerequisites really work.
4. Use TODO.md as the only task status list. Mark one row IN_PROGRESS before editing. Work to the requested boundary. If no larger scope was given, complete one task. In a phase request, repeat task by task until its exit gate.
5. If blocked, record what failed, attempts and the smallest next action. Mark BLOCKED and continue independent authorized work. Do not invent missing human play, approvals or test results. P3.4 can remain outstanding during P4 and P5 only as described in the roadmap. DEFERRED is for P6 if explicitly skipped.

## Engineering rules

- Python 3.12, one worker, one owner per room. Room state stays in memory. Do not add services, shared state, native extensions or dependencies to solve hypothetical future scale. Evaluate changes against the [ADRs](docs/adr/README.md). Record a material design change and its evidence before building on it.
- Use plain functions, named constants with units, simple data classes and typed module boundaries. Keep modules small enough to follow a turn without tracing inheritance. Add an abstraction only when an actual second use or a concrete test boundary needs one.
- Keep simulation pure and deterministic. Inject monotonic time into room tests. Check both moves against the same board. No network, file or SQL wait inside the simulation or room owner. Bound queues and waits. Track, cancel and await background tasks on exit.
- Treat browser messages as untrusted. Validate version, shape, size, rate, phase and active connection. Keep secrets out of code, URLs, logs, fixtures, screenshots and metrics. Bind loopback by default. Use keyboard-friendly browser controls and visible status. No frontend build system for this scope.
- Keep fast tests independent of external services. Cover success, invalid input and a failure path for changed behavior. Reproduce a defect with a failing test when practical. Prefer a fake clock and explicit synchronization to sleep-based race tests.

## Verify and hand off

Document every change in the same task, including configuration and documentation changes. Record what changed, why, and how it was verified in the handoff. Preserve previous phase evidence.

From the project virtual environment, use `python -m pytest -q`, `python -m ruff check .` and `python -m ruff format --check .` once available. P0.1 starts with install and imports. Run focused tests while editing and the full default suite at phase boundaries. Do the specified live, browser, storage or benchmark check when its task requires it. Distinguish not run, failed and passed.

Mark DONE only when task deliverables and checks are evidenced. Update [handoff](docs/HANDOFF.md) with commands, results, changed files, limitations and next eligible ID. Update the README for setup changes, architecture for contract changes, and [interview notes](docs/INTERVIEW.md) for lessons. Keep measured claims tied to a dated report. Close a phase only when its exit evidence exists. Report user-visible progress concisely and name remaining risks.

## Publish each completed phase

The owner authorized pushing each verified phase to https://github.com/LakshayRathore18/ArenaNet.git on main. Include the phase number in the commit message. Review the staged diff for unrelated files, private information and generated artifacts. Include the updated tracker and handoff. Confirm the origin URL before pushing, never force-push, and verify that `git ls-remote origin refs/heads/main` matches `git rev-parse HEAD`. Report the commit link or document any blocker.
