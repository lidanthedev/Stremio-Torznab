from __future__ import annotations

import logging
from typing import Any

import httpx

from ..config import Settings

log = logging.getLogger(__name__)

STREMIO_ID_PREFIXES = ("tt", "tmdb:", "tvdb:", "kitsu:", "mal:", "anime:")

STREMIO_TYPES = ("movie", "series", "anime", "tv", "events")


class StremioError(Exception):
    pass


class StremioClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(
                connect=settings.http_connect_timeout,
                read=settings.http_timeout,
                write=settings.http_timeout,
                pool=settings.http_timeout,
            ),
            follow_redirects=True,
            headers={
                "User-Agent": "stremio-torznab/0.1 (+https://github.com/local/stremio-torznab)",
                "Accept": "application/json",
            },
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def fetch_manifest(self) -> dict[str, Any]:
        url = f"{self._base}/manifest.json"
        log.debug("fetching stremio manifest %s", url)
        try:
            r = await self._client.get(url)
        except httpx.HTTPError as e:
            raise StremioError(f"manifest request failed: {e}") from e
        if r.status_code != 200:
            raise StremioError(f"manifest HTTP {r.status_code}")
        try:
            data = r.json()
        except ValueError as e:
            raise StremioError("manifest is not JSON") from e
        if not isinstance(data, dict):
            raise StremioError("manifest must be a JSON object")
        return data

    async def fetch_streams(self, content_type: str, stremio_id: str) -> list[dict[str, Any]]:
        url = f"{self._base}/stream/{content_type}/{stremio_id}.json"
        log.debug("fetching stremio streams %s", url)
        try:
            r = await self._client.get(url)
        except httpx.HTTPError as e:
            raise StremioError(f"stream request failed: {e}") from e
        if r.status_code == 404:
            log.debug("no streams for %s/%s (404)", content_type, stremio_id)
            return []
        if r.status_code != 200:
            raise StremioError(f"stream HTTP {r.status_code}")
        try:
            data = r.json()
        except ValueError as e:
            raise StremioError("stream response is not JSON") from e
        if not isinstance(data, dict):
            raise StremioError("stream response must be a JSON object")
        streams = data.get("streams", [])
        if not isinstance(streams, list):
            raise StremioError("'streams' must be a list")
        return streams

    @property
    def _base(self) -> str:
        return self._settings.addon_url


__all__ = ["STREMIO_ID_PREFIXES", "STREMIO_TYPES", "StremioClient", "StremioError"]
