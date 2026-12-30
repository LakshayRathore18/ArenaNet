from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.ready = True
    try:
        yield
    finally:
        app.state.ready = False


def create_app() -> FastAPI:
    app = FastAPI(title="ArenaNet", lifespan=lifespan)
    app.state.ready = False

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        if not app.state.ready:
            raise HTTPException(status_code=503, detail="Server is not ready")
        return {"status": "ok"}

    return app


app = create_app()
