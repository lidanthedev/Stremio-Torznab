from __future__ import annotations

from app.mapper.stream import _categories, map_streams
from app.parser.query import parse_query

_BASE = "http://localhost:8000"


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
        base_url=_BASE,
    )
    assert len(items) == 1
    xml = items[0].xml
    assert "<title>Foo.mkv</title>" in xml
    assert "download/" in xml
    assert ".torrent" in xml
    assert "resolution" in xml


def test_map_stream_with_infohash_produces_download_url() -> None:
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
        base_url=_BASE,
    )
    assert len(items) == 1
    xml = items[0].xml
    assert "download/ab12cd34ab12cd34ab12cd34ab12cd34ab12cd34.torrent" in xml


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
        base_url=_BASE,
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


def test_stremthru_url_extracts_hash_for_download() -> None:
    parsed = parse_query(t="movie", params={"imdbid": "tt0111161"})
    stremthru_url = (
        "https://stremthrufortheweebs.midnightignite.me/stremio/torz/"
        "eyJzdG9yZXMiOlt7ImMiOiJ0YiIsInQiOiJhNmMwYjg3NS1iYzA3LTQyYjUtODJmNi"
        "-wMTdjYTNkMGYyMTgifV19/_/strem/tt0903747/tb/"
        "71feec966a66cedfba5556f464b9c7c4286f6883/-1/"
    )
    streams = [
        {
            "url": stremthru_url,
            "name": "1080p WEB-DL",
            "description": "1.4 GB",
            "behaviorHints": {"filename": "test.mkv", "videoSize": 1500000000},
        }
    ]
    items = map_streams(
        streams=streams,
        query=parsed,
        imdb_hint=parsed.imdb,
        tvdb_hint=None,
        tmdb_hint=None,
        base_url=_BASE,
    )
    assert len(items) == 1
    xml = items[0].xml
    assert "download/71feec966a66cedfba5556f464b9c7c4286f6883.torrent" in xml


def test_comet_url_extracts_hash_for_download() -> None:
    parsed = parse_query(t="movie", params={"imdbid": "tt0111161"})
    comet_url = (
        "https://cometfortheweebs.midnightignite.me/eyJtYXhSZXN1bHRz/"
        "playback/1857bb63daa8f8f886d52d4b33e920ef61f8dce7/0/0/n/n"
        "?torrent_name=test.mkv&name=Movie&media_id=tt0111161"
    )
    streams = [
        {
            "url": comet_url,
            "name": "1080p",
            "description": "1.4 GB",
            "behaviorHints": {"filename": "test.mkv", "videoSize": 1500000000},
        }
    ]
    items = map_streams(
        streams=streams,
        query=parsed,
        imdb_hint=parsed.imdb,
        tvdb_hint=None,
        tmdb_hint=None,
        base_url=_BASE,
    )
    assert len(items) == 1
    xml = items[0].xml
    assert "download/1857bb63daa8f8f886d52d4b33e920ef61f8dce7.torrent" in xml
