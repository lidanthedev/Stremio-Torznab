from __future__ import annotations

import logging
from urllib.parse import quote

import httpx

from ..parser.query import StremioContentType

log = logging.getLogger(__name__)

_IMDB_SUGGEST = "https://v2.sg.media-imdb.com/suggestion/{prefix}/{query}.json"
_TIMEOUT = 5.0

_MOVIE_TYPES = {"feature", "short", "video", "tvMovie", "movie"}
_TV_TYPES = {"tvSeries", "tvMiniSeries", "tvSpecial", "tvShort"}


class SearchResolver:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def aclose(self) -> None:
        await self._client.aclose()

    async def resolve(self, query: str) -> list[tuple[StremioContentType, str]]:
        if not query or not query.strip():
            return []
        q = query.strip()
        prefix = q[0].lower()
        if not prefix.isalpha():
            prefix = "0"
        url = _IMDB_SUGGEST.format(prefix=prefix, query=quote(q))
        log.debug("IMDb suggest: %s", url)
        try:
            r = await self._client.get(url, timeout=_TIMEOUT)
            if r.status_code != 200:
                log.warning("IMDb suggest HTTP %d for %r", r.status_code, q)
                return []
            data = r.json()
        except Exception as e:
            log.warning("IMDb suggest failed for %r: %s", q, e)
            return []

        results: list[tuple[StremioContentType, str]] = []
        for item in data.get("d", []):
            imdb_id = item.get("id")
            qid = item.get("qid", "")
            if not imdb_id or not imdb_id.startswith("tt"):
                continue
            ct: StremioContentType
            if qid in _TV_TYPES:
                ct = "series"
            elif qid in _MOVIE_TYPES:
                ct = "movie"
            else:
                ct = "movie"
            results.append((ct, imdb_id))
        log.info("IMDb suggest for %r: %d results", q, len(results))
        return results[:5]


__all__ = ["SearchResolver"]
