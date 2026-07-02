from __future__ import annotations

import hashlib
import time
from typing import Any


def bencode(data: Any) -> bytes:
    if isinstance(data, int):
        return b"i" + str(data).encode() + b"e"
    if isinstance(data, bytes):
        return str(len(data)).encode() + b":" + data
    if isinstance(data, str):
        encoded = data.encode()
        return str(len(encoded)).encode() + b":" + encoded
    if isinstance(data, list):
        return b"l" + b"".join(bencode(i) for i in data) + b"e"
    if isinstance(data, dict):
        items = b"".join(bencode(k) + bencode(v) for k, v in data.items())
        return b"d" + items + b"e"
    raise TypeError(f"Cannot bencode {type(data)}")


def _piece_length(file_length: int) -> int:
    if file_length <= 0:
        return 262144
    target_pieces = 128
    length = max(262144, file_length // target_pieces)
    length = 1 << (length - 1).bit_length()
    return max(262144, min(length, 4194304))


def generate_torrent(
    *,
    stream_url: str,
    filename: str,
    file_size: int,
    trackers: list[str] | None = None,
) -> bytes:
    created_at = int(time.time())
    piece_len = _piece_length(file_length=file_size)
    num_pieces = max(1, -(-file_size // piece_len))
    pieces = b"\x00" * 20 * num_pieces

    info: dict[str, Any] = {
        "name": filename,
        "piece length": piece_len,
        "pieces": pieces,
        "length": file_size,
    }

    root: dict[str, Any] = {
        "creation date": created_at,
        "created by": "stremio-torznab/0.1",
        "info": info,
    }

    if trackers:
        root["announce"] = trackers[0]
        if len(trackers) > 1:
            root["announce-list"] = [trackers]
    else:
        root["announce"] = "udp://tracker.opentrackr.org:1337/announce"
        root["url-list"] = stream_url

    return bencode(root)


def make_info_hash(torrent_bytes: bytes) -> str:
    info_dict = _extract_info(torrent_bytes)
    return hashlib.sha1(bencode(info_dict)).hexdigest()  # noqa: S324


def _extract_info(torrent_bytes: bytes) -> dict[str, Any]:
    _, rest = _bdecode_partial(torrent_bytes)
    if not isinstance(rest, dict):
        return {}
    info = rest.get(b"info")
    if isinstance(info, dict):
        return info
    return {}


def _bdecode_partial(data: bytes) -> tuple[int, Any]:
    if not data:
        return 0, None
    first = data[0:1]
    if first == b"i":
        end = data.index(b"e", 1)
        return end + 1, int(data[1:end])
    if first == b"l":
        pos = 1
        items: list[Any] = []
        while pos < len(data) and data[pos : pos + 1] != b"e":
            consumed, item = _bdecode_partial(data[pos:])
            items.append(item)
            pos += consumed
        return pos + 1, items
    if first == b"d":
        pos = 1
        items_dict: dict[Any, Any] = {}
        while pos < len(data) and data[pos : pos + 1] != b"e":
            consumed_key, key = _bdecode_partial(data[pos:])
            pos += consumed_key
            consumed_val, val = _bdecode_partial(data[pos:])
            pos += consumed_val
            items_dict[key] = val
        return pos + 1, items_dict
    colon = data.index(b":", 1)
    length = int(data[:colon])
    start = colon + 1
    return start + length, data[start : start + length]
