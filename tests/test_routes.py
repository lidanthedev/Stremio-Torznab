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


def _movie_streams_response(filename: str = "Cyberpunk.Edgerunners.mkv") -> dict[str, Any]:
    return {
        "streams": [
            {
                "url": "https://example.com/file.mkv",
                "name": "1080p",
                "description": f"{filename} 1080p 1.4 GB",
                "behaviorHints": {"filename": filename, "videoSize": 1500000},
            }
        ]
    }


def _tv_streams_response() -> dict[str, Any]:
    return {
        "streams": [
            {
                "url": "https://example.com/ep.mkv",
                "behaviorHints": {"filename": "ep.mkv", "videoSize": 1234},
            }
        ]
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
async def test_bare_search_with_no_params_uses_discovery_seed() -> None:
    app = create_app()
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{ADDON_BASE}/manifest.json").respond(200, json=_manifest())
        mock.get(f"{ADDON_BASE}/stream/movie/tt0111161.json").respond(
            200, json=_movie_streams_response()
        )
        async with _client_for_app(app) as client:
            r = await client.get("/api?t=search&extended=1")
    assert r.status_code == 200
    assert b"<rss" in r.content
    assert b"<item>" in r.content


@pytest.mark.asyncio
async def test_text_search_resolves_via_imdb_suggest() -> None:
    app = create_app()
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{ADDON_BASE}/manifest.json").respond(200, json=_manifest())
        mock.get("https://v2.sg.media-imdb.com/suggestion/c/cyberpunk.json").respond(
            200,
            json={
                "d": [
                    {
                        "id": "tt12590266",
                        "l": "Cyberpunk: Edgerunners",
                        "qid": "tvSeries",
                        "y": 2022,
                    },
                ]
            },
        )
        mock.get(f"{ADDON_BASE}/stream/series/tt12590266.json").respond(
            200, json=_movie_streams_response("Cyberpunk.Edgerunners.S01E01.mkv")
        )
        async with _client_for_app(app) as client:
            r = await client.get("/api?t=search&q=cyberpunk")
    assert r.status_code == 200
    assert b"<item>" in r.content
    assert b"Cyberpunk" in r.content


@pytest.mark.asyncio
async def test_search_movie_uses_stremio_stream_endpoint() -> None:
    app = create_app()
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{ADDON_BASE}/manifest.json").respond(200, json=_manifest())
        mock.get(f"{ADDON_BASE}/stream/movie/tt0111161.json").respond(
            200, json=_movie_streams_response("Shawshank.mkv")
        )
        async with _client_for_app(app) as client:
            r = await client.get("/api?t=movie&imdbid=tt0111161")
    assert r.status_code == 200
    assert b"<rss" in r.content
    assert b"<item>" in r.content
    assert b"Shawshank.mkv" in r.content


@pytest.mark.asyncio
async def test_tvsearch_with_season_episode() -> None:
    app = create_app()
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{ADDON_BASE}/manifest.json").respond(200, json=_manifest())
        mock.get(f"{ADDON_BASE}/stream/series/tt0903747:1:1.json").respond(
            200, json=_tv_streams_response()
        )
        async with _client_for_app(app) as client:
            r = await client.get("/api?t=tvsearch&imdbid=tt0903747&season=1&ep=1")
    assert b"<item>" in r.content
    assert b'name="season" value="1"' in r.content


@pytest.mark.asyncio
async def test_search_with_cat_tv_uses_tv_seed() -> None:
    app = create_app()
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{ADDON_BASE}/manifest.json").respond(200, json=_manifest())
        mock.get(f"{ADDON_BASE}/stream/series/tt0903747.json").respond(
            200, json=_tv_streams_response()
        )
        async with _client_for_app(app) as client:
            r = await client.get("/api?t=search&cat=5000")
    assert b"<item>" in r.content


def test_settings_normalize_addon_url() -> None:
    os.environ["STREMIO_TORZNAB_ADDON_URL"] = "https://example.com/stremio/manifest.json/"
    s = Settings()
    assert s.addon_url == "https://example.com/stremio"
