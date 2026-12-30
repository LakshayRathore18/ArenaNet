# 002 · A single Python application

**Accepted for Phase 0** · Owner authorization on 2026-12-30 · [Evidence](../RESEARCH.md#engineering-evidence-and-its-limits)

**Problem.** Each extra runtime adds setup, debugging and integration work. The student knows C++ and wants hands-on backend experience with FastAPI. The project must run offline after setup.

**Choice.** Python 3.12, FastAPI, Uvicorn with WebSocket support, asyncio and strict message validation. Serve the browser assets from the application. Keep modules for network, room lifecycle and game rules in one process. Develop in WSL2 with a virtual environment, retaining a native Windows launch option. Docker is useful for the optional database. No GPU, external API or hosted service.

| Candidate | Why it is plausible | Why defer it |
|---|---|---|
| C++ server | Familiar, explicit control of memory and CPU | More work to integrate asynchronous networking, schema validation, builds and debugging before the first human game |
| Go server | Compiled executable and straightforward concurrent room loops, as in the source audit | A third language and a different backend stack for a small simulation |
| Python with only a WebSocket library | Very small transport surface | Static serving, HTTP diagnostics and validation would need separate plumbing |
| Python gateway plus C++ engine process | Isolates CPU work | IPC, versioning and failure recovery become mandatory before CPU pressure is established |
| Separate lobby, match and account services | Independent scaling and release schedules | One developer, one game and no independent consumers yet |

**Consequences.** One debugger can trace an entire turn. One stalled loop affects every room, a restart ends all games, and Python object allocation or JSON encoding might dominate. Extra workers create separate registries.

**Revisit** after [a matched baseline](../TESTING.md) shows the target is missed repeatedly. If profiles isolate simulation CPU, compare a small C++ implementation of the same pure step against identical fixtures, including conversion cost. If writes or JSON dominate, a faster game loop alone would miss the cause.
