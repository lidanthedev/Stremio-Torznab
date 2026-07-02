from __future__ import annotations

from app.parser.query import parse_query


def test_movie_imdb() -> None:
    parsed = parse_query(t="movie", params={"imdbid": "tt0111161"})
    assert parsed.kind == "movie"
    assert parsed.content_type == "movie"
    assert parsed.stremio_ids == ["tt0111161"]
    assert parsed.imdb == "tt0111161"


def test_movie_tmdb() -> None:
    parsed = parse_query(t="movie", params={"tmdbid": "tmdb:603"})
    assert parsed.stremio_ids == ["tmdb:603"]


def test_tvsearch_with_season_episode() -> None:
    parsed = parse_query(
        t="tvsearch",
        params={"imdbid": "tt0903747", "season": "1", "ep": "1"},
    )
    assert parsed.content_type == "series"
    assert parsed.stremio_ids == ["tt0903747:1:1"]
    assert parsed.season == 1
    assert parsed.episode == 1


def test_tvsearch_tvdb_only() -> None:
    parsed = parse_query(t="tvsearch", params={"tvdbid": "tvdb:81189"})
    assert parsed.stremio_ids == ["tvdb:81189"]


def test_search_falls_through() -> None:
    parsed = parse_query(t="search", params={"q": "matrix"})
    assert parsed.kind == "search"
    assert parsed.content_type == "movie"
    assert parsed.stremio_ids == []
    assert parsed.raw_q == "matrix"


def test_search_with_imdb_in_query() -> None:
    parsed = parse_query(t="search", params={"q": "tt0111161"})
    assert parsed.stremio_ids == ["tt0111161"]
