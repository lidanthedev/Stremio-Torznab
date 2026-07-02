from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime
from xml.sax.saxutils import escape as xml_escape
from xml.sax.saxutils import quoteattr as xml_quoteattr

from .caps import ATOM_NS, NEWZNAB_NS, RSS_XML_DECL, TORZNAB_NS

QUOTE_ENT = "\x22"
APOS_ENT = "&apos;"
QUOTE_TO_ENT = {"\x22": QUOTE_ENT, "'": APOS_ENT}


def _esc(v: object) -> str:
    return xml_escape("" if v is None else str(v), QUOTE_TO_ENT)


def _attr(v: object) -> str:
    return xml_quoteattr("" if v is None else str(v))


def render_channel(*, items: Iterable[str], generator: str = "stremio-torznab/0.1") -> str:
    now = datetime.now(UTC).strftime("%a, %d %b %Y %H:%M:%S +0000")
    body = "\n".join(items)
    return (
        f"{RSS_XML_DECL}\n"
        f'<rss version="2.0"\n'
        f'     xmlns:newznab="{NEWZNAB_NS}"\n'
        f'     xmlns:torznab="{TORZNAB_NS}"\n'
        f'     xmlns:atom="{ATOM_NS}">\n'
        f"  <channel>\n"
        f'    <atom:link href="" rel="self" type="application/rss+xml"/>\n'
        f"    <title>stremio-torznab</title>\n"
        f"    <description>Stremio-backed Torznab results</description>\n"
        f"    <language>en-US</language>\n"
        f"    <category>5000</category>\n"
        f"    <lastBuildDate>{now}</lastBuildDate>\n"
        f"    <generator>{_esc(generator)}</generator>\n"
        f"{body}\n"
        f"  </channel>\n"
        f"</rss>\n"
    )


def render_item(
    *,
    title: str,
    guid: str,
    link: str,
    pub_date: str,
    description: str,
    size_bytes: int,
    info_hash: str | None,
    magnet_url: str | None,
    category_ids: list[int],
    seeders: int | None,
    leechers: int | None,
    resolution: str | None,
    codec: str | None,
    audio: str | None,
    team: str | None,
    source: str | None,
    imdb: str | None,
    tvdb: str | None,
    tmdb: str | None,
    season: int | None,
    episode: int | None,
    cached_free: bool,
) -> str:
    items_extra: list[str] = [
        f'<torznab:attr name="category" value="{int(c)}"/>' for c in category_ids
    ]
    items_extra.append(f'<torznab:attr name="size" value="{int(size_bytes)}"/>')

    extra_attrs: list[str] = []
    if resolution:
        extra_attrs.append(f'<torznab:attr name="resolution" value="{_esc(resolution)}"/>')
    if codec:
        extra_attrs.append(f'<torznab:attr name="video" value="{_esc(codec)}"/>')
    if audio:
        extra_attrs.append(f'<torznab:attr name="audio" value="{_esc(audio)}"/>')
    if team:
        extra_attrs.append(f'<torznab:attr name="team" value="{_esc(team)}"/>')
    if source:
        extra_attrs.append(f'<torznab:attr name="tag" value="source:{_esc(source)}"/>')
    if season is not None:
        extra_attrs.append(f'<torznab:attr name="season" value="{int(season)}"/>')
    if episode is not None:
        extra_attrs.append(f'<torznab:attr name="episode" value="{int(episode)}"/>')
    if imdb:
        extra_attrs.append(f'<torznab:attr name="imdb" value="{_esc(imdb)}"/>')
    if tvdb:
        extra_attrs.append(f'<torznab:attr name="tvdbid" value="{_esc(tvdb)}"/>')
    if tmdb:
        extra_attrs.append(f'<torznab:attr name="tmdbid" value="{_esc(tmdb)}"/>')
    if seeders is not None:
        extra_attrs.append(f'<torznab:attr name="seeders" value="{int(seeders)}"/>')
    if leechers is not None:
        extra_attrs.append(f'<torznab:attr name="leechers" value="{int(leechers)}"/>')
    if info_hash:
        extra_attrs.append(f'<torznab:attr name="infohash" value="{_esc(info_hash)}"/>')
    if magnet_url:
        extra_attrs.append(f'<torznab:attr name="magneturl" value="{_esc(magnet_url)}"/>')
    if cached_free:
        extra_attrs.append('<torznab:attr name="downloadvolumefactor" value="0"/>')
        extra_attrs.append('<torznab:attr name="uploadvolumefactor" value="1"/>')

    enclosure_url = link if link.startswith(("http://", "https://")) else ""
    enclosure_xml = ""
    if enclosure_url:
        enclosure_xml = (
            f"\n      <enclosure url={xml_quoteattr(enclosure_url)} "
            'length="0" type="application/x-bittorrent"/>'
        )

    return (
        "    <item>\n"
        f"      <title>{_esc(title)}</title>\n"
        f'      <guid isPermaLink="false">{_esc(guid)}</guid>\n'
        f"      <link>{_esc(link)}</link>\n"
        f"      <pubDate>{_esc(pub_date)}</pubDate>\n"
        f"      <description>{_esc(description)}</description>\n"
        f"      <size>{int(size_bytes)}</size>\n"
        f"      <category>{_esc(str(category_ids[0])) if category_ids else ''}</category>\n"
        f"      {''.join(items_extra)}{''.join(extra_attrs)}{enclosure_xml}\n"
        "    </item>"
    )


__all__ = ["render_channel", "render_item"]
