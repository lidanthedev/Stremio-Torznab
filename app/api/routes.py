from __future__ import annotations

import asyncio
import logging
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse, Response

from ..config import Settings
from ..mapper.stream import map_streams
from ..parser.query import ParsedQuery, parse_query
from ..stremio.client import StremioClient
from ..stremio.search import SearchResolver
from ..torznab.caps import render_caps, render_error
from ..torznab.channel import render_channel

log = logging.getLogger(__name__)

router = APIRouter()


def _client(request: Request) -> StremioClient:
    return request.app.state.stremio


def _resolver(request: Request) -> SearchResolver:
    return request.app.state.search_resolver


def _settings(request: Request) -> Settings:
    return request.app.state.settings


def _build_self_url(request: Request) -> str:
    return str(request.base_url).rstrip("/") + "/api"


def _check_apikey(request: Request, apikey: str | None) -> Response | None:
    s = _settings(request)
    if not s.require_api_key:
        return None
    if not apikey or apikey != s.api_key:
        return PlainTextResponse(
            render_error(error_code=100, description="Invalid or missing apikey"),
            status_code=401,
            media_type="application/xml",
        )
    return None


@router.get("/api", response_class=PlainTextResponse, response_model=None)
async def api_root(request: Request):
    return await _dispatch(request, dict(request.query_params))


@router.get("/api/", response_class=PlainTextResponse, response_model=None)
async def api_root_slash(request: Request):
    return await _dispatch(request, dict(request.query_params))


@router.get("/api/api", include_in_schema=False)
@router.get("/api/api/", include_in_schema=False)
async def api_double_root(request: Request) -> Response:
    return await _dispatch(request, dict(request.query_params))


@router.get("/api/caps", include_in_schema=False)
async def api_caps(request: Request) -> str:
    return render_caps(title=_settings(request).title, server_url=_build_self_url(request))


async def _fetch_streams_for_ids(
    *,
    client: StremioClient,
    content_type: str,
    ids: list[str],
) -> list[dict[str, Any]]:
    async def fetch_one(sid: str) -> list[dict[str, Any]]:
        try:
            return await client.fetch_streams(content_type, sid)
        except Exception as e:
            log.warning("stream fetch failed for %s/%s: %s", content_type, sid, e)
            return []

    nested = await asyncio.gather(*(fetch_one(s) for s in ids))
    return [s for block in nested for s in block]


async def _resolve_and_fetch(
    *,
    client: StremioClient,
    resolver: SearchResolver,
    parsed: ParsedQuery,
) -> list[dict[str, Any]]:
    if parsed.stremio_ids:
        return await _fetch_streams_for_ids(
            client=client,
            content_type=parsed.content_type,
            ids=parsed.stremio_ids,
        )

    q = parsed.raw_q
    if not q:
        return []

    resolved = await resolver.resolve(q)
    if not resolved:
        log.info("IMDb suggest returned no results for %r", q)
        return []

    movie_ids = [imdb_id for ct, imdb_id in resolved if ct == "movie"]
    tv_ids = [imdb_id for ct, imdb_id in resolved if ct == "series"]

    all_streams: list[dict[str, Any]] = []
    if movie_ids:
        all_streams.extend(
            await _fetch_streams_for_ids(client=client, content_type="movie", ids=movie_ids)
        )
    if tv_ids:
        all_streams.extend(
            await _fetch_streams_for_ids(client=client, content_type="series", ids=tv_ids)
        )
    return all_streams


async def _dispatch_search(request: Request, t: str, params: dict[str, str]) -> str:
    client = _client(request)
    resolver = _resolver(request)
    parsed = parse_query(t=t, params=params)

    streams = await _resolve_and_fetch(client=client, resolver=resolver, parsed=parsed)

    log.info(
        "search t=%s q=%r ids=%s → %d streams",
        t,
        parsed.raw_q,
        parsed.stremio_ids,
        len(streams),
    )

    mapped = map_streams(
        streams=streams,
        query=parsed,
        imdb_hint=parsed.imdb,
        tvdb_hint=parsed.tvdb,
        tmdb_hint=parsed.tmdb,
        base_url=_build_self_url(request).rsplit("/api", 1)[0],
    )
    items_xml = [m.xml for m in mapped]
    return render_channel(items=items_xml)


async def _dispatch(request: Request, params: dict[str, str]):
    t = (params.get("t") or "").lower()
    if not t:
        return render_error(error_code=200, description="Missing 't' parameter")
    if (auth := _check_apikey(request, params.get("apikey"))) is not None:
        return auth
    if t == "caps":
        return render_caps(title=_settings(request).title, server_url=_build_self_url(request))
    if t in {"search", "tvsearch", "movie", "music", "details", "getnfo", "get"}:
        return await _dispatch_search(request, t, params)
    return render_error(error_code=202, description=f"Unsupported function '{t}'")
