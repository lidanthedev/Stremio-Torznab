from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import format_datetime
from typing import Any
from urllib.parse import urlencode

from ..api.download import register_stream
from ..parser.query import ParsedQuery, StremioContentType
from ..torznab.channel import render_item

_INFOHASH_RE = re.compile(r"^[0-9a-fA-F]{40}$")
_STREMTHRU_HASH_RE = re.compile(r"/tb/([0-9a-fA-F]{40})/")
_COMET_HASH_RE = re.compile(r"/playback/([0-9a-fA-F]{40})/")

_RES_RE = re.compile(r"\b(2160p|1440p|1080p|720p|480p|360p|4k|uhd)\b", re.IGNORECASE)
_CODEC_RE = re.compile(r"\b(av1|hevc|x265|h\.?264|x264|h\.?265|x265|avc)\b", re.IGNORECASE)
_AUDIO_RE = re.compile(
    r"\b(atmos|truehd|dts-?hd|dts|ddp\s*5\.1|ddp|dd\s*5\.1|dd|aac(?:\s*2\.0|\s*5\.1)?|eac3|opus|flac)\b",
    re.IGNORECASE,
)
_SIZE_RE = re.compile(r"([\d.]+)\s*(TB|GB|MB|KB)", re.IGNORECASE)
_TEAM_RE = re.compile(r"-([A-Za-z0-9]+)(?:\.[a-zA-Z0-9]{2,4})?$")
_SEEDERS_RE = re.compile(r"(?:👥|👤|seeders?[:\s]*)\s*(\d+)", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class MappedItem:
    xml: str


def _parse_size(label: str) -> int | None:
    m = _SIZE_RE.search(label)
    if not m:
        return None
    try:
        n = float(m.group(1))
    except ValueError:
        return None
    unit = m.group(2).upper()
    mult = {
        "TB": 1024**4,
        "GB": 1024**3,
        "MB": 1024**2,
        "KB": 1024,
    }[unit]
    return int(n * mult)


def _matches_size(*, label: str, search_size: int | None) -> bool:
    if not search_size:
        return True
    sz = _parse_size(label)
    if sz is None:
        return True
    return abs(sz - search_size) / max(sz, 1) < 0.2


def _first(pattern: re.Pattern[str], text: str) -> str | None:
    m = pattern.search(text or "")
    return m.group(1) if m else None


def _team_from_filename(fn: str) -> str | None:
    if not fn:
        return None
    base = fn.rsplit("/", 1)[-1]
    m = _TEAM_RE.search(base)
    if m:
        return m.group(1)
    return None


def _cached(behavior: dict[str, Any] | None, name: str, description: str) -> bool:
    if behavior and isinstance(behavior.get("cached"), bool):
        return bool(behavior["cached"])
    hay = f"{name or ''} {description or ''}".lower()
    return any(k in hay for k in ("freeleech", "✅", "free", "cached"))


def _is_cached(behavior: dict[str, Any] | None, name: str, description: str) -> bool:
    desc = description or ""
    cached_marker = "cached" in desc.lower() or "✅" in desc
    return _cached(behavior, name, description) or cached_marker


def _trackers_from_sources(sources: Any) -> list[str]:
    out: list[str] = []
    if not isinstance(sources, list):
        return out
    for s in sources:
        if isinstance(s, dict):
            uri = s.get("source")
        elif isinstance(s, str):
            uri = s
        else:
            uri = None
        if isinstance(uri, str) and uri.startswith(("udp://", "http://", "https://", "wss://")):
            out.append(uri)
    return out


def _http_link(stream: dict[str, Any]) -> str | None:
    url = stream.get("url")
    return url if isinstance(url, str) and url else None


def _infohash_from_stream(stream: dict[str, Any]) -> str | None:
    ih = stream.get("infoHash")
    if isinstance(ih, str) and _INFOHASH_RE.match(ih):
        return ih.lower()
    for key in ("hash", "infohash"):
        v = stream.get(key)
        if isinstance(v, str) and _INFOHASH_RE.match(v):
            return v.lower()
    url = stream.get("url")
    if isinstance(url, str):
        m = _STREMTHRU_HASH_RE.search(url) or _COMET_HASH_RE.search(url)
        if m:
            return m.group(1).lower()
    return None


def _make_magnet(info_hash: str, *, trackers: list[str]) -> str:
    xt = f"magnet:?xt=urn:btih:{info_hash}"
    if trackers:
        return xt + "&" + urlencode([("tr", t) for t in trackers])
    return xt


def _stable_guid(stream: dict[str, Any], info_hash: str | None) -> str:
    if info_hash:
        return f"stremio-torznab:infohash:{info_hash}"
    s = stream.get("url") or stream.get("name") or ""
    digest = hashlib.sha256(s.encode("utf-8", "replace")).hexdigest()
    return "stremio-torznab:hash:" + digest


def map_stream_to_item(
    *,
    stream: dict[str, Any],
    query: ParsedQuery,
    imdb_hint: str | None,
    tvdb_hint: str | None,
    tmdb_hint: str | None,
    base_url: str,
) -> MappedItem | None:
    name = (stream.get("name") or "").strip()
    description = (stream.get("description") or "").strip()
    behavior = stream.get("behaviorHints") or {}
    if not isinstance(behavior, dict):
        behavior = {}

    filename = ""
    if isinstance(behavior.get("filename"), str):
        filename = behavior["filename"].strip()
    blob = "\n".join(p for p in (filename, name, description) if p)

    size_bytes = behavior.get("videoSize") if isinstance(behavior, dict) else None
    if not isinstance(size_bytes, int) or size_bytes <= 0:
        size_bytes = _parse_size(blob)
    if not (isinstance(size_bytes, int) and size_bytes > 0):
        size_bytes = 1

    info_hash = _infohash_from_stream(stream)
    http_link = _http_link(stream)

    if info_hash is None and http_link is None:
        return None

    stream_url = http_link or ""
    torrent_hash = info_hash or hashlib.sha256(stream_url.encode()).hexdigest()[:40]
    download_url = f"{base_url}/download/{torrent_hash}.torrent"

    if filename:
        title = filename
    elif name:
        title = name
    elif description:
        title = description.splitlines()[0]
    else:
        title = hashlib.sha256(stream_url.encode("utf-8", "replace")).hexdigest()[:16]

    register_stream(
        info_hash=torrent_hash,
        stream_url=stream_url,
        filename=title,
        file_size=size_bytes,
    )
    title_normalized = _normalize_title(title)

    resolution = _first(_RES_RE, blob)
    codec = _first(_CODEC_RE, blob)
    audio = _first(_AUDIO_RE, blob)
    team = _team_from_filename(filename) or _team_from_filename(title)

    seeders_raw = stream.get("seeders")
    if isinstance(seeders_raw, (int, float)) and seeders_raw >= 0:
        seeders = int(seeders_raw)
    else:
        seeders = None
    if seeders is None and (m := _SEEDERS_RE.search(blob)):
        seeders = int(m.group(1))
    leechers_raw = stream.get("leechers")
    if isinstance(leechers_raw, (int, float)) and leechers_raw >= 0:
        leechers = int(leechers_raw)
    else:
        leechers = None

    src = stream.get("source")
    indexer = src if isinstance(src, str) else None
    parent_raw = stream.get("name")
    parent_name = parent_raw if isinstance(parent_raw, str) else None

    pub_date = format_datetime(datetime.now(UTC))

    cats = _categories(query.content_type, resolution=resolution, explicit=query.categories)

    xml = render_item(
        title=title_normalized,
        guid=_stable_guid(stream, info_hash),
        link=download_url,
        pub_date=pub_date,
        description=description or title_normalized,
        size_bytes=size_bytes,
        info_hash=info_hash,
        magnet_url=None,
        category_ids=cats,
        seeders=seeders,
        leechers=leechers,
        resolution=resolution,
        codec=codec,
        audio=audio,
        team=team,
        source=indexer or parent_name,
        imdb=imdb_hint,
        tvdb=tvdb_hint,
        tmdb=tmdb_hint,
        season=query.season,
        episode=query.episode,
        cached_free=_is_cached(behavior, name, description),
    )
    return MappedItem(xml=xml)


def _normalize_title(t: str) -> str:
    t = re.sub(r"[\u200b-\u200f\u00a0]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _categories(
    content_type: StremioContentType,
    *,
    resolution: str | None,
    explicit: list[int] | None = None,
) -> list[int]:
    if explicit:
        return explicit
    cats: list[int] = []
    if content_type == "movie":
        cats.append(2000)
        if resolution:
            r = resolution.lower()
            if r in ("2160p", "1440p", "4k", "uhd"):
                cats.append(2045)
            elif r == "1080p" or r == "720p":
                cats.append(2040)
            elif r in ("480p", "360p"):
                cats.append(2030)
        cats.append(2080)
    elif content_type == "series":
        cats.append(5000)
        cats.append(5030 if resolution in ("480p", "720p", "480") else 5040)
        cats.append(5080)
    elif content_type == "anime":
        cats.append(5000)
        cats.append(5070)
    else:
        cats.append(2000)
    return cats


def map_streams(
    *,
    streams: list[dict[str, Any]],
    query: ParsedQuery,
    imdb_hint: str | None,
    tvdb_hint: str | None,
    tmdb_hint: str | None,
    base_url: str,
) -> list[MappedItem]:
    items: list[MappedItem] = []
    for s in streams:
        mapped = map_stream_to_item(
            stream=s,
            query=query,
            imdb_hint=imdb_hint,
            tvdb_hint=tvdb_hint,
            tmdb_hint=tmdb_hint,
            base_url=base_url,
        )
        if mapped is not None:
            items.append(mapped)
    return items


__all__ = ["MappedItem", "map_stream_to_item", "map_streams"]
