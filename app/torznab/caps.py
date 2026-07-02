from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any
from xml.sax.saxutils import escape as xml_escape
from xml.sax.saxutils import quoteattr as xml_quoteattr

RSS_XML_DECL = '<?xml version="1.0" encoding="UTF-8"?>'
NEWZNAB_NS = "http://www.newznab.com/DTD/2010/feeds/attributes/"
TORZNAB_NS = "http://torznab.com/schemas/2015/feed"
ATOM_NS = "http://www.w3.org/2005/Atom"

TORZNAB_CATS = (
    (
        2000,
        "Movies",
        (
            (2010, "Foreign"),
            (2020, "Other"),
            (2030, "SD"),
            (2040, "HD"),
            (2045, "UHD"),
            (2050, "BluRay"),
            (2060, "3D"),
            (2070, "DVD"),
            (2080, "WEB-DL"),
            (2090, "Unknown"),
        ),
    ),
    (
        5000,
        "TV",
        (
            (5020, "Foreign"),
            (5030, "SD"),
            (5040, "HD"),
            (5045, "UHD"),
            (5050, "Other"),
            (5060, "Sport"),
            (5070, "Anime"),
            (5080, "Documentary"),
        ),
    ),
    (7000, "Books", ()),
    (
        3000,
        "Audio",
        (
            (3010, "MP3"),
            (3020, "Video"),
            (3030, "Audiobook"),
            (3040, "Lossless"),
            (3050, "Other"),
            (3060, "Foreign"),
        ),
    ),
)


QUOTE_ENT = "\x22"
APOS_ENT = "&apos;"
QUOTE_TO_ENT = {"\x22": QUOTE_ENT, "'": APOS_ENT}


def _esc(v: Any) -> str:
    return xml_escape("" if v is None else str(v), QUOTE_TO_ENT)


def _attr(v: Any) -> str:
    return xml_quoteattr("" if v is None else str(v))


def render_caps(*, title: str, server_url: str) -> str:
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    cat_xml_lines: list[str] = []
    for cid, name, subs in TORZNAB_CATS:
        if not subs:
            cat_xml_lines.append(f'    <category id="{cid}" name="{_esc(name)}"/>')
        else:
            sub_xml = "".join(_subcat(subs))
            cat_xml_lines.append(
                f'    <category id="{cid}" name="{_esc(name)}">{sub_xml}</category>'
            )
    cat_xml = "\n".join(cat_xml_lines)

    caps_open = (
        f'<caps xmlns:newznab="{NEWZNAB_NS}" xmlns:torznab="{TORZNAB_NS}" xmlns:atom="{ATOM_NS}">'
    )
    server_line = (
        f'  <server title="{_esc(title)}" version="1.0" '
        f'strapline="Torznab indexer backed by Stremio" email="" '
        f'url="{_esc(server_url)}"/>'
    )
    tv_search = (
        '    <tv-search available="yes" '
        'supportedParams="q,rid,tvdbid,tmdbid,imdbid,season,ep" searchEngine="raw"/>'
    )
    movie_search = (
        '    <movie-search available="yes" supportedParams="q,imdbid,tmdbid" searchEngine="raw"/>'
    )
    audio_search = (
        '    <audio-search available="yes" supportedParams="q,artist,album" searchEngine="raw"/>'
    )
    return (
        f"{RSS_XML_DECL}\n"
        f"{caps_open}\n"
        f"{server_line}\n"
        f'  <limits max="100" default="50"/>\n'
        f"  <searching>\n"
        f'    <search available="yes" supportedParams="q" searchEngine="raw"/>\n'
        f"{tv_search}\n"
        f"{movie_search}\n"
        f"{audio_search}\n"
        f'    <book-search available="no" supportedParams="q" searchEngine="raw"/>\n'
        f"  </searching>\n"
        f"  <categories>\n{cat_xml}\n  </categories>\n"
        f"  <tags>\n"
        f'    <tag name="anonymous" description="Streams proxied anonymously via Stremio"/>\n'
        f'    <tag name="internal" description="Internal tag emitted by stremio-torznab"/>\n'
        f"  </tags>\n"
        f'  <build date="{now}" version="0.1.0"/>\n'
        f"</caps>\n"
    )


def _subcat(subs: Iterable[tuple[int, str]]) -> list[str]:
    return [f'<subcat id="{cid}" name="{_esc(name)}"/>' for cid, name in subs]


def render_error(*, error_code: int, description: str) -> str:
    code_map = {
        100: "Incorrect user credentials",
        101: "Account suspended",
        102: "Insufficient privileges/not authorized",
        103: "Registration denied",
        104: "Registration not available",
        200: "Missing parameter",
        201: "Incorrect parameter",
        202: "No such function",
        203: "Function not available",
        300: "No such item",
        500: "Other error",
    }
    msg = code_map.get(error_code, "Other error")
    return f'{RSS_XML_DECL}\n<error code="{error_code}" description={_attr(description or msg)}/>\n'


__all__ = [
    "ATOM_NS",
    "NEWZNAB_NS",
    "RSS_XML_DECL",
    "TORZNAB_NS",
    "render_caps",
    "render_error",
]
