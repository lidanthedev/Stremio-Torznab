from __future__ import annotations

import argparse
import logging
import os

import uvicorn

from .config import ENV_PREFIX, configure_logging, load_settings


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="stremio-torznab",
        description="Torznab indexer backed by a Stremio addon.",
    )
    parser.add_argument("--host", default=None, help="bind host")
    parser.add_argument("--port", type=int, default=None, help="bind port")
    parser.add_argument("--reload", action="store_true", help="auto-reload (dev only)")
    parser.add_argument("--log-level", default=None, help="log level (DEBUG/INFO/WARNING/ERROR)")
    args = parser.parse_args()

    if args.host:
        os.environ[f"{ENV_PREFIX}HOST"] = args.host
    if args.port:
        os.environ[f"{ENV_PREFIX}PORT"] = str(args.port)
    if args.log_level:
        os.environ[f"{ENV_PREFIX}LOG_LEVEL"] = args.log_level

    configure_logging(args.log_level)
    log = logging.getLogger("stremio-torznab")
    log.info("starting server")

    s = load_settings()
    uvicorn.run(
        "app.main:app",
        host=s.host,
        port=s.port,
        reload=args.reload,
        log_level=(args.log_level or s.log_level).lower(),
    )


if __name__ == "__main__":
    main()
