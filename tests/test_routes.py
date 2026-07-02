from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
import respx
from asgi_lifespan import LifespanManager

from app.config import Settings
from app.main import create_app

ADDON_BASE = "https://example.com/stremio"
ADDON_URL = f"{ADDON_BASE}/manifest.json"


def _manifest() -> dict[str, Any]:
    return {
        "id": "community.example",
        "name": "Test Addon",
        "version": "0.0.1",
        "resources": [
            {
                "name": "stream",
                "types": ["movie", "series"],
                "idPrefixes": ["tt", "tmdb:", "tvdb:"],
            }
        ],
        "types": ["movie", "series"],
        "catalogs": [],
    }


@asynccontextmanager
async def _client_for_app(app: Any) -> AsyncIterator[httpx.AsyncClient]:
    async with LifespanManager(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            yield c


@pytest.fixture(autouse=True)
def _env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STREMIO_TORZNAB_ADDON_URL", ADDON_URL)
    monkeypatch.setenv("STREMIO_TORZNAB_API_KEY", "")
    monkeypatch.setenv("STREMIO_TORZNAB_LOG_LEVEL", "WARNING")


@pytest.mark.asyncio
async def test_caps_endpoint_returns_xml() -> None:
    app = create_app()
    async with _client_for_app(app) as client:
        r = await client.get("/api?t=caps")
    assert r.status_code == 200
    assert b"<caps" in r.content


@pytest.mark.asyncio
async def test_search_movie_uses_stremio_stream_endpoint() -> None:
    app = create_app()
    with respx.mock(base_url=ADDON_BASE, assert_all_called=False) as mock:
        mock.get("/manifest.json").respond(200, json=_manifest())
        mock.get("/stream/movie/tt0111161.json").respond(
            200,
            json={
                "streams": [
                    {
                        "url": "https://example.com/file.mkv",
                        "name": "1080p",
                        "description": "Matrix 1999 1.4 GB",
                        "behaviorHints": {"filename": "Matrix.mkv", "videoSize": 1500000},
                    }
                ]
            },
        )
        async with _client_for_app(app) as client:
            r = await client.get("/api?t=movie&imdbid=tt0111161")
    assert r.status_code == 200
    assert b"<rss" in r.content
    assert b"<item>" in r.content
    assert b"Matrix.mkv" in r.content


@pytest.mark.asyncio
async def test_tvsearch_with_season_episode() -> None:
    app = create_app()
    with respx.mock(base_url=ADDON_BASE, assert_all_called=False) as mock:
        mock.get("/manifest.json").respond(200, json=_manifest())
        mock.get("/stream/series/tt0903747:1:1.json").respond(
            200,
            json={
                "streams": [
                    {
                        "url": "https://example.com/ep.mkv",
                        "behaviorHints": {"filename": "ep.mkv", "videoSize": 1234},
                    }
                ]
            },
        )
        async with _client_for_app(app) as client:
            r = await client.get("/api?t=tvsearch&imdbid=tt0903747&season=1&ep=1")
    assert b"<item>" in r.content
    assert b'name="season" value="1"' in r.content


def test_settings_normalize_addon_url() -> None:
    os.environ["STREMIO_TORZNAB_ADDON_URL"] = "https://example.com/stremio/manifest.json/"
    s = Settings()
    assert s.addon_url == "https://example.com/stremio"
