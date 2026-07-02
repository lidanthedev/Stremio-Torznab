from __future__ import annotations

import logging
import threading
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import Response

from ..torznab.torrent import generate_torrent

log = logging.getLogger(__name__)

router = APIRouter()

_lock = threading.Lock()
_registry: dict[str, dict[str, Any]] = {}


def register_stream(*, info_hash: str, stream_url: str, filename: str, file_size: int) -> None:
    with _lock:
        _registry[info_hash] = {
            "stream_url": stream_url,
            "filename": filename,
            "file_size": file_size,
        }


@router.get("/download/{info_hash}.torrent", include_in_schema=False)
async def download_torrent(info_hash: str, request: Request) -> Response:
    with _lock:
        entry = _registry.get(info_hash)
    if not entry:
        return Response(content=b"Torrent not found", status_code=404, media_type="text/plain")

    torrent_bytes = generate_torrent(
        stream_url=entry["stream_url"],
        filename=entry["filename"],
        file_size=entry["file_size"],
    )

    return Response(
        content=torrent_bytes,
        media_type="application/x-bittorrent",
        headers={
            "Content-Disposition": f'attachment; filename="{entry["filename"]}.torrent"',
        },
    )
