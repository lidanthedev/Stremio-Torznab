from __future__ import annotations

from app.mapper.stream import _categories, map_streams
from app.parser.query import parse_query


def test_map_stream_with_url_only() -> None:
    parsed = parse_query(t="movie", params={"imdbid": "tt0111161"})
    streams = [
        {
            "url": "https://example.com/file.mkv",
            "name": "1080p WEB-DL",
            "description": "Foo 1080p WEB-DL DD+ 5.1 1.4 GB",
            "behaviorHints": {"videoSize": 1500000000, "filename": "Foo.mkv"},
        }
    ]
    items = map_streams(
        streams=streams,
        query=parsed,
        imdb_hint=parsed.imdb,
        tvdb_hint=None,
        tmdb_hint=None,
    )
    assert len(items) == 1
    xml = items[0].xml
    assert "<title>Foo.mkv</title>" in xml
    assert "infohash" not in xml.lower()
    assert "magneturl" not in xml.lower()
    assert "resolution" in xml


def test_map_stream_with_infohash_produces_magnet() -> None:
    parsed = parse_query(t="movie", params={"imdbid": "tt0111161"})
    streams = [
        {
            "infoHash": "ab12cd34" * 5,
            "name": "1080p",
            "description": "1.4 GB",
            "behaviorHints": {"filename": "bar.mkv"},
        }
    ]
    items = map_streams(
        streams=streams,
        query=parsed,
        imdb_hint=parsed.imdb,
        tvdb_hint=None,
        tmdb_hint=None,
    )
    assert len(items) == 1
    xml = items[0].xml
    assert "magnet:?xt=urn:btih:" in xml
    assert "ab12cd34" in xml


def test_map_stream_season_episode_attrs() -> None:
    parsed = parse_query(
        t="tvsearch",
        params={"imdbid": "tt0903747", "season": "1", "ep": "2"},
    )
    streams = [
        {
            "url": "https://example.com/x.mkv",
            "behaviorHints": {"filename": "ep.mkv", "videoSize": 1234},
        }
    ]
    items = map_streams(
        streams=streams,
        query=parsed,
        imdb_hint=parsed.imdb,
        tvdb_hint=None,
        tmdb_hint=None,
    )
    assert len(items) == 1
    xml = items[0].xml
    assert 'name="season" value="1"' in xml
    assert 'name="episode" value="2"' in xml


def test_explicit_categories_override_content_type() -> None:
    result = _categories("movie", resolution=None, explicit=[5000, 5040])
    assert result == [5000, 5040]


def test_no_explicit_categories_uses_content_type() -> None:
    result = _categories("movie", resolution=None)
    assert 2000 in result
    assert 2080 in result
