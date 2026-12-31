# Developer guide

## Before you start

Use the [local setup](../../README.md#run-locally) with Python 3.12. On later visits repeat the PATH or activation step. If imports fail, check that `python -m pip --version` points inside the environment. Direct dependencies live in [pyproject.toml](../../pyproject.toml) and the install pins live in [requirements.txt](../../requirements.txt). Check both after changing a dependency.

To use a different port, include it in the page address and set `ARENA_ALLOWED_ORIGINS` to that exact origin before starting Uvicorn. Multiple origins are comma-separated. Keep the server and tests on loopback for development.

| Scope | Command |
| --- | --- |
| Rules, room clock, registry and message parsing | `python -m pytest -q tests/unit` |
| Gateway, recovery, metrics and hosted settings | `python -m pytest -q tests/integration` |
| All default checks | `python -m pytest -q` |

## Try a networked match

The original Grid Duel integration tests start their own one-worker Uvicorn process on a free loopback port. They start two matches, steer both seats, compare the shared snapshots and wait for the 30-second retention period. They also verify recovery, transport rejection and server shutdown. Run them from the project root with the virtual environment active.

**PowerShell**

```powershell
$env:ARENA_RUN_LIVE = '1'
python -m pytest -q tests/integration/test_live.py
Remove-Item Env:ARENA_RUN_LIVE
```

**WSL or Linux**

```bash
ARENA_RUN_LIVE=1 python -m pytest -q tests/integration/test_live.py
```

The default test command skips these loopback tests. For custom clients, use the [v1 wire examples](../architecture/REFERENCE.md#example-messages-for-tests).

## Measure local performance

While playing, turn on **Stats**. **Input** measures the time from sending a paddle target until the server acknowledges that input. **FPS** counts canvas draws per second. A high frame rate and a slow connection can happen together.

The server exposes aggregate counters and timing buckets. Run the following command from the project root against a running server with the virtual environment active. [Local metrics](http://127.0.0.1:8000/metrics)

```text
python tools/load.py --url ws://127.0.0.1:8000/ws --pairs 1 --warmup 30 --duration 300 --seed 42
```

On native Windows, the benchmark runner starts and stops its own servers on loopback port 8765. The default matrix runs nine trials and takes about 50 minutes. Results go in `.bench`, which Git ignores.

```powershell
& ./tools/benchmark.ps1 -Output .bench/phase5-baseline
python -m tools.summarize .bench/phase5-baseline
```

The original Grid Duel workload met both latency targets at ten pairs in three trials. See the workload, thresholds and per-trial results. [Measurement contract](../TESTING.md#p5-measurement-contract) · [Loopback baseline](../benchmarks/2026-12-30-loopback.md)

## Run the browser tests

The app runs with Python alone. The optional browser tests use Node.js 20 or newer and exercise the live server with independent browser contexts. Start ArenaNet with the [local command](../../README.md#run-locally), then run these commands in another PowerShell shell to use installed Microsoft Edge.

```powershell
npm.cmd ci --prefix tests/browser
$env:ARENA_BROWSER_CHANNEL = 'msedge'
npm.cmd --prefix tests/browser test
Remove-Item Env:ARENA_BROWSER_CHANNEL
```

Set `ARENA_BROWSER_URL` if the server is on a different origin. With `ARENA_BROWSER_CHANNEL` unset, Playwright uses its installed Chromium browser. [Playwright browser setup](https://playwright.dev/docs/browsers)

## Replay a round without a server

With the virtual environment active, run `python -m pytest -q tests/unit/test_hockey.py` or try this from the project root.

```python
from app.hockey import new_rink, step

state = new_rink()
while state.outcome is None:
    state = step(state, {})

print(state.tick, state.a.score, state.b.score, state.outcome)
```

With idle paddles, A wins 5–3 on tick 508. To move A during the opening hold, try `step(new_rink(), {"A": (290, 620)})`. [Rules](../architecture/REFERENCE.md#deterministic-rules)
