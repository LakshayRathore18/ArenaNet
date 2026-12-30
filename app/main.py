from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from os import getenv
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.gateway import Gateway
from app.registry import Registry

DEFAULT_ORIGIN = "http://127.0.0.1:8000"
WEB_DIR = Path(__file__).resolve().parent.parent / "web"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    registry = Registry()
    app.state.gateway = Gateway(registry, app.state.allowed_origins)
    app.state.ready = True
    try:
        yield
    finally:
        app.state.ready = False
        await registry.shutdown()


def create_app() -> FastAPI:
    app = FastAPI(title="ArenaNet", lifespan=lifespan)
    app.state.ready = False
    origins = getenv("ARENA_ALLOWED_ORIGINS", DEFAULT_ORIGIN)
    app.state.allowed_origins = frozenset(
        origin.strip() for origin in origins.split(",") if origin.strip()
    )

    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(WEB_DIR / "index.html")

    @app.websocket("/ws")
    async def play(socket: WebSocket) -> None:
        if not app.state.ready:
            await socket.close(code=1013)
            return
        await app.state.gateway.handle(socket)

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        if not app.state.ready:
            raise HTTPException(status_code=503, detail="Server is not ready")
        return {"status": "ok"}

    return app


app = create_app()
