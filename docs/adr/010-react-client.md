# 010 · React for the browser UI

**Accepted for Phase 8** · Owner approval on 2026-12-31 · [Verification](../project/HANDOFF.md#2026-12-31--p81--react-migration-based-on-238c162)

React components render the lobby, match controls and dialogs. A browser session module owns the socket, reconnect timers and accepted snapshots. Canvas drawing and input keep their existing animation loop, with React refs supplying the elements. The game still uses one address for the page and `/ws`, and the same Python room decides the outcome. FastAPI serves the Vite build. Node is a build dependency.

Plain JavaScript preserved the original build-free setup. The owner chose React to structure the UI. A separate frontend deployment would add a second origin and release path to a single-page game. React rendering for every animation frame would couple UI work to the input and drawing loop. The chosen setup keeps those two update rates independent.

The migration adds a lockfile and build step. Revisit the build setup if a clean checkout cannot reproduce the frontend, or the canvas integration if the browser scenarios show delayed-start, input or recovery regressions. [Browser scenarios](../guides/TESTING.md#browser-checks)
