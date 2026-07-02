from __future__ import annotations

import httpx
import pytest
import respx

from app.stremio.search import SearchResolver

IMDB_SUGGEST = "https://v2.sg.media-imdb.com"


@pytest.mark.asyncio
async def test_resolve_returns_imdb_ids() -> None:
    with respx.mock(base_url=IMDB_SUGGEST) as mock:
        mock.get("/suggestion/c/cyberpunk.json").respond(
            200,
            json={
                "d": [
                    {"id": "tt12590266", "l": "Cyberpunk: Edgerunners", "qid": "tvSeries"},
                    {"id": "tt3810192", "l": "Cyberpunk 2077", "qid": "videoGame"},
                ]
            },
        )
        async with httpx.AsyncClient() as client:
            resolver = SearchResolver(client)
            results = await resolver.resolve("cyberpunk")
    assert len(results) == 2
    assert results[0] == ("series", "tt12590266")
    assert results[1] == ("movie", "tt3810192")


@pytest.mark.asyncio
async def test_resolve_empty_query() -> None:
    async with httpx.AsyncClient() as client:
        resolver = SearchResolver(client)
        assert await resolver.resolve("") == []
        assert await resolver.resolve("   ") == []


@pytest.mark.asyncio
async def test_resolve_no_results() -> None:
    with respx.mock(base_url=IMDB_SUGGEST) as mock:
        mock.get("/suggestion/x/xyznonexistent.json").respond(200, json={})
        async with httpx.AsyncClient() as client:
            resolver = SearchResolver(client)
            results = await resolver.resolve("xyznonexistent")
    assert results == []


@pytest.mark.asyncio
async def test_resolve_caps_at_five() -> None:
    with respx.mock(base_url=IMDB_SUGGEST) as mock:
        mock.get("/suggestion/a/a.json").respond(
            200,
            json={
                "d": [{"id": f"tt{i:07d}", "l": f"Movie {i}", "qid": "feature"} for i in range(10)]
            },
        )
        async with httpx.AsyncClient() as client:
            resolver = SearchResolver(client)
            results = await resolver.resolve("a")
    assert len(results) == 5
