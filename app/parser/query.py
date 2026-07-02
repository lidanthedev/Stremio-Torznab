from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

StremioContentType = Literal["movie", "series", "anime", "tv"]
SearchKind = Literal["movie", "tvsearch", "search", "music"]


_IMDB_RE = re.compile(r"^tt(\d+)$")
_TMDB_RE = re.compile(r"^tmdb:(\d+)$", re.IGNORECASE)
_TVDB_RE = re.compile(r"^tvdb:(\d+)$", re.IGNORECASE)

# Torznab category → Stremio content type mapping
CAT_MOVIE = 2000
CAT_TV = 5000
CAT_AUDIO = 3000

# Discovery seeds: well-known IMDb IDs that most addons serve streams for.
# Used when Prowlarr/Sonarr sends a bare t=search with no query terms.
DISCOVERY_SEED_MOVIE = "tt0111161"
DISCOVERY_SEED_TV = "tt0903747"


@dataclass(frozen=True, slots=True)
class ParsedQuery:
    kind: SearchKind
    content_type: StremioContentType
    stremio_ids: list[str]
    raw_q: str | None = None
    season: int | None = None
    episode: int | None = None
    imdb: str | None = None
    tmdb: str | None = None
    tvdb: str | None = None
    categories: list[int] | None = None
    extended: bool = False


def parse_categories(raw: str | None) -> list[int]:
    if not raw:
        return []
    cats: list[int] = []
    for part in raw.split(","):
        part = part.strip()
        if part.isdigit():
            cats.append(int(part))
    return cats


def _norm_imdb(v: str | None) -> str | None:
    if not v:
        return None
    v = v.strip()
    m = _IMDB_RE.match(v)
    if m:
        return f"tt{m.group(1)}"
    digits = re.sub(r"\D", "", v)
    if digits:
        return f"tt{digits}"
    return None


def _norm_tmdb(v: str | None) -> str | None:
    if not v:
        return None
    v = v.strip()
    m = _TMDB_RE.match(v)
    if m:
        return f"tmdb:{m.group(1)}"
    digits = re.sub(r"\D", "", v)
    if digits:
        return f"tmdb:{digits}"
    return None


def _norm_tvdb(v: str | None) -> str | None:
    if not v:
        return None
    v = v.strip()
    m = _TVDB_RE.match(v)
    if m:
        return f"tvdb:{m.group(1)}"
    digits = re.sub(r"\D", "", v)
    if digits:
        return f"tvdb:{digits}"
    return None


def _safe_int(v: str | None, *, minimum: int | None = None) -> int | None:
    if v is None or v == "":
        return None
    try:
        n = int(v)
    except (TypeError, ValueError):
        return None
    if minimum is not None and n < minimum:
        return None
    return n


def discovery_ids(categories: list[int] | None) -> tuple[StremioContentType, list[str]]:
    if not categories:
        return ("movie", [DISCOVERY_SEED_MOVIE])
    has_movie = any(c // 1000 == 2 for c in categories)
    has_tv = any(c // 1000 == 5 for c in categories)
    if has_tv and not has_movie:
        return ("series", [DISCOVERY_SEED_TV])
    return ("movie", [DISCOVERY_SEED_MOVIE])


def parse_query(*, t: str, params: dict[str, str]) -> ParsedQuery:
    kind: SearchKind
    if t == "movie":
        kind = "movie"
    elif t == "tvsearch":
        kind = "tvsearch"
    elif t == "music":
        kind = "music"
    else:
        kind = "search"

    imdb = _norm_imdb(params.get("imdbid"))
    tmdb = _norm_tmdb(params.get("tmdbid"))
    tvdb = _norm_tvdb(params.get("tvdbid"))
    rid = _norm_imdb(params.get("rid"))

    season = _safe_int(params.get("season"), minimum=0)
    episode = _safe_int(params.get("ep"), minimum=0)
    q = params.get("q") or None
    cats = parse_categories(params.get("cat"))
    extended = params.get("extended") in ("1", "true", "yes")

    if kind == "movie":
        ids: list[str] = []
        if imdb:
            ids.append(imdb)
        if tmdb:
            ids.append(tmdb)
        content_type: StremioContentType = "movie"
        if not ids:
            ct, seed_ids = discovery_ids(cats)
            ids.extend(seed_ids)
            content_type = ct
        return ParsedQuery(
            kind=kind,
            content_type=content_type,
            stremio_ids=ids,
            raw_q=q,
            imdb=imdb,
            tmdb=tmdb,
            categories=cats,
            extended=extended,
        )

    if kind == "tvsearch":
        ids = []
        base_imdb = imdb or rid
        if base_imdb and season is not None and episode is not None:
            ids.append(f"{base_imdb}:{season}:{episode}")
        elif base_imdb:
            ids.append(base_imdb)
        if tmdb:
            ids.append(tmdb)
        if tvdb:
            ids.append(tvdb)
        content_type_series: StremioContentType = "series"
        if not ids:
            ct, seed_ids = discovery_ids(cats)
            ids.extend(seed_ids)
            content_type_series = ct
        return ParsedQuery(
            kind=kind,
            content_type=content_type_series,
            stremio_ids=ids,
            raw_q=q,
            season=season,
            episode=episode,
            imdb=imdb or rid,
            tmdb=tmdb,
            tvdb=tvdb,
            categories=cats,
            extended=extended,
        )

    if kind == "music":
        ids = []
        if imdb:
            ids.append(imdb)
        if tmdb:
            ids.append(tmdb)
        if tvdb:
            ids.append(tvdb)
        return ParsedQuery(
            kind=kind,
            content_type="anime",
            stremio_ids=ids,
            raw_q=q,
            imdb=imdb,
            tmdb=tmdb,
            tvdb=tvdb,
            categories=cats,
            extended=extended,
        )

    ids = []
    if imdb:
        ids.append(imdb)
    elif (imdb_from_q := _norm_imdb(q)) is not None:
        ids.append(imdb_from_q)
    if tmdb:
        ids.append(tmdb)
    content_type: StremioContentType = "movie"
    if not ids and not q:
        ct, seed_ids = discovery_ids(cats)
        ids.extend(seed_ids)
        content_type = ct
    return ParsedQuery(
        kind=kind,
        content_type=content_type,
        stremio_ids=ids,
        raw_q=q,
        imdb=imdb,
        tmdb=tmdb,
        tvdb=tvdb,
        categories=cats,
        extended=extended,
    )


__all__ = [
    "CAT_MOVIE",
    "CAT_TV",
    "ParsedQuery",
    "SearchKind",
    "StremioContentType",
    "discovery_ids",
    "parse_categories",
    "parse_query",
]

