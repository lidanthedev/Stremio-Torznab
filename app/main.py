from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse, Response

from .api.download import router as download_router
from .api.routes import router as api_router
from .config import configure_logging, load_settings
from .stremio.client import StremioClient, StremioError
from .stremio.search import SearchResolver

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    import httpx

    settings = app.state.settings
    app.state.stremio = StremioClient(settings)
    app.state.search_resolver = SearchResolver(
        httpx.AsyncClient(
            timeout=httpx.Timeout(connect=5.0, read=10.0, write=10.0, pool=10.0),
            follow_redirects=True,
            headers={"User-Agent": "stremio-torznab/0.1"},
        )
    )
    log.info("stremio client pointed at %s", settings.addon_url or "(not configured)")
    try:
        yield
    finally:
        client: StremioClient = app.state.stremio
        await client.aclose()
        await app.state.search_resolver.aclose()


def create_app() -> FastAPI:
    settings = load_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.title,
        version="0.1.0",
        docs_url="/docs",
        redoc_url=None,
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )
    app.state.settings = settings

    @app.exception_handler(StremioError)
    async def _stremio_error(request: Request, exc: StremioError) -> Response:
        log.warning("stremio error: %s", exc)
        return PlainTextResponse(f"upstream error: {exc}", status_code=502)

    app.include_router(api_router)
    app.include_router(download_router)

    @app.get("/", include_in_schema=False)
    async def root() -> PlainTextResponse:
        msg = f"{settings.title} — Torznab indexer backed by Stremio.\nTry: /api?t=caps\n"
        return PlainTextResponse(msg)

    return app


app = create_app()
