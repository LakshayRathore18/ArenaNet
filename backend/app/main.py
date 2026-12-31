from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from ipaddress import ip_address
from os import getenv
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.gateway import Gateway
from app.registry import Registry

DEFAULT_ORIGIN = "http://127.0.0.1:8000"
WEB_BUILD_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"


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
    on_render = getenv("RENDER") == "true"
    default_origin = getenv("RENDER_EXTERNAL_URL", "") if on_render else DEFAULT_ORIGIN
    origins = getenv("ARENA_ALLOWED_ORIGINS", default_origin)
    app.state.allowed_origins = frozenset(
        origin.strip() for origin in origins.split(",") if origin.strip()
    )

    assets = WEB_BUILD_DIR / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        page = WEB_BUILD_DIR / "index.html"
        if not page.is_file():
            raise HTTPException(
                status_code=503,
                detail="Build the frontend with npm --prefix frontend run build.",
            )
        return FileResponse(page, headers={"Cache-Control": "no-cache"})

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

    @app.get("/metrics", include_in_schema=False)
    async def metrics(request: Request) -> JSONResponse:
        if on_render:
            # A reverse proxy can appear as a local client.
            raise HTTPException(status_code=404)
        try:
            loopback = (
                request.client is not None
                and ip_address(request.client.host).is_loopback
            )
        except ValueError:
            loopback = False
        if not loopback:
            raise HTTPException(status_code=404)
        if not app.state.ready:
            raise HTTPException(status_code=503, detail="Server is not ready")
        gateway = app.state.gateway
        registry = gateway.registry
        data = registry.metrics.report(
            gateway.open_sockets, [room.phase for room in registry.rooms.values()]
        )
        return JSONResponse(data, headers={"Cache-Control": "no-store"})

    return app


app = create_app()
