from __future__ import annotations

from app.parser.query import (
    DISCOVERY_SEED_MOVIE,
    DISCOVERY_SEED_TV,
    parse_categories,
    parse_query,
)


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


def test_search_no_params_uses_discovery_seed() -> None:
    parsed = parse_query(t="search", params={})
    assert parsed.kind == "search"
    assert parsed.content_type == "movie"
    assert DISCOVERY_SEED_MOVIE in parsed.stremio_ids


def test_search_with_q_no_imdb_match_leaves_empty_ids() -> None:
    parsed = parse_query(t="search", params={"q": "matrix"})
    assert parsed.stremio_ids == []
    assert parsed.raw_q == "matrix"


def test_search_with_imdb_in_query() -> None:
    parsed = parse_query(t="search", params={"q": "tt0111161"})
    assert parsed.stremio_ids == ["tt0111161"]


def test_search_with_cat_movie() -> None:
    parsed = parse_query(t="search", params={"cat": "2000"})
    assert DISCOVERY_SEED_MOVIE in parsed.stremio_ids


def test_search_with_cat_tv() -> None:
    parsed = parse_query(t="search", params={"cat": "5000,5040"})
    assert parsed.content_type == "series"
    assert DISCOVERY_SEED_TV in parsed.stremio_ids


def test_extended_flag() -> None:
    parsed = parse_query(t="search", params={"extended": "1"})
    assert parsed.extended is True


def test_categories_parsed() -> None:
    parsed = parse_query(t="movie", params={"imdbid": "tt0111161", "cat": "2000,2040"})
    assert parsed.categories == [2000, 2040]


def test_parse_categories_empty() -> None:
    assert parse_categories(None) == []
    assert parse_categories("") == []


def test_parse_categories_single() -> None:
    assert parse_categories("2000") == [2000]


def test_parse_categories_multi() -> None:
    assert parse_categories("2000,5000,5040") == [2000, 5000, 5040]


def test_tvsearch_no_ids_uses_tv_seed() -> None:
    parsed = parse_query(t="tvsearch", params={"cat": "5030,5040"})
    assert parsed.stremio_ids == [DISCOVERY_SEED_TV]
    assert parsed.content_type == "series"


def test_movie_no_ids_uses_movie_seed() -> None:
    parsed = parse_query(t="movie", params={})
    assert parsed.stremio_ids == [DISCOVERY_SEED_MOVIE]
    assert parsed.content_type == "movie"


def test_movie_no_ids_with_tv_cat_uses_tv_seed() -> None:
    parsed = parse_query(t="movie", params={"cat": "5000"})
    assert parsed.stremio_ids == [DISCOVERY_SEED_TV]
    assert parsed.content_type == "series"
