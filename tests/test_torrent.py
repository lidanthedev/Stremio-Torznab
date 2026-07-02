from __future__ import annotations

from app.torznab.torrent import bencode, generate_torrent


def test_bencode_int() -> None:
    assert bencode(42) == b"i42e"


def test_bencode_bytes() -> None:
    assert bencode(b"hello") == b"5:hello"


def test_bencode_str() -> None:
    assert bencode("hello") == b"5:hello"


def test_bencode_list() -> None:
    assert bencode([1, b"two", "three"]) == b"li1e3:two5:threee"


def test_bencode_dict() -> None:
    result = bencode({b"key": b"val"})
    assert result == b"d3:key3:vale"


def test_generate_torrent_produces_valid_bencode() -> None:
    torrent = generate_torrent(
        stream_url="https://example.com/video.mkv",
        filename="video.mkv",
        file_size=1000000,
    )
    assert torrent.startswith(b"d")
    assert b"url-list" in torrent
    assert b"https://example.com/video.mkv" in torrent
    assert b"video.mkv" in torrent


def test_generate_torrent_with_trackers() -> None:
    torrent = generate_torrent(
        stream_url="https://example.com/video.mkv",
        filename="video.mkv",
        file_size=1000000,
        trackers=["udp://tracker1.example.com:6969", "udp://tracker2.example.com:6969"],
    )
    assert b"announce-list" in torrent
    assert b"udp://tracker1.example.com:6969" in torrent
    assert b"udp://tracker2.example.com:6969" in torrent
