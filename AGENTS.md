# AGENTS.md — Working Conventions

Project: **stremio-torznab** — a Torznab indexer API that proxies search queries to a Stremio addon (e.g. AIOStreams) so that *arr apps (Sonarr/Radarr/Lidarr) can download content from Stremio providers.

## Stack

- **Python**: 3.12+
- **Package manager / runner**: `uv` (Astral)
- **Web framework**: FastAPI + Uvicorn
- **HTTP client**: httpx (async)
- **Validation**: pydantic v2 + pydantic-settings
- **XML**: lxml (c14n-safe escape only; produce RSS 2.0 by string-building — RSS is small enough)
- **Type-checker**: `ty` (Astral)
- **Linter / formatter**: `ruff`
- **Tests**: pytest + pytest-asyncio + respx (httpx mocking)

## Setup

```bash
uv sync
```

Installs everything incl. dev group into `.venv`.

## Commands

| Task | Command |
|---|---|
| Run dev server | `uv run fastapi dev app/main.py` |
| Run prod server | `uv run fastapi run app/main.py --host 0.0.0.0 --port 8000` |
| Lint | `uv run ruff check .` |
| Lint + autofix | `uv run ruff check --fix .` |
| Format | `uv run ruff format .` |
| Type-check | `uv run ty check app` |
| Test | `uv run pytest` |
| Test single | `uv run pytest tests/test_foo.py -k "caps"` |

## Conventions

- **Layout**: `app/` package with submodules (`api`, `stremio`, `torznab`, `parser`, `mapper`, `config`, `cli`).
- **Always async**: routes and IO are `async def`.
- **No comments** in committed code unless a docstring is genuinely needed.
- **Type hints everywhere**. No `# type: ignore` without a reason on the same line.
- **Imports**: ordered by ruff (`I`). Always use `from __future__ import annotations` at top of module.
- **Naming**: `snake_case` for functions/modules, `PascalCase` for classes, `UPPER_SNAKE` for constants.
- **Settings**: configured via `pydantic-settings` from environment variables prefixed `STREMIO_TORZNAB_`.
- **Paths**: root-relative, no `os.path`. Use `pathlib.Path`.
- **Errors**: raise, do not return sentinel values. Translate to HTTP at the edge (single exception handler in `main.py`).
- **Logging**: structured `logging.getLogger(__name__)`. No `print`.
- **Tests**: every module in `app/` gets `tests/test_<module>.py`. Use `respx` to mock httpx.

## Domain Glossary

- **`caps`** — Torznab `/api?t=caps` — indexer capabilities, must return XML. *arr apps use this to discover supported search functions and categories.
- **`tvsearch`** — `?t=tvsearch&q=…&season=…&ep=…&tvdbid=…&rid=…` from Sonarr/Lidarr.
- **`movie`** — `?t=movie&q=…&imdbid=…&tmdbid=…` from Radarr.
- **`search`** — generic free-text.
- **`music`** — `?t=music&q=…&artist=…&album=…` (Lidarr audio); map to Stremio `type=anime`/`series` heuristically; ship as a best-effort fallback.
- **Stremio id format**: `tt1234567` (IMDb), `tt1234567:1:1` (IMDb + season + episode), `tmdb:123`, `tvdb:123`, `kitsu:123`, `mal:123`.

## Configuration (env vars)

| var | default | meaning |
|---|---|---|
| `STREMIO_TORZNAB_HOST` | `0.0.0.0` | bind host |
| `STREMIO_TORZNAB_PORT` | `8000` | bind port |
| `STREMIO_TORZNAB_ADDON_URL` | _(required)_ | upstream Stremio addon base URL (must include configuration suffix) |
| `STREMIO_TORZNAB_API_KEY` | _empty_ | optional apikey clients must present |
| `STREMIO_TORZNAB_HTTP_TIMEOUT` | `20.0` | upstream hgttp timeout seconds |
| `STREMIO_TORZNAB_TITLE` | `Stremio Torznab` | caps `<server title=…>` |
| `STREMIO_TORZNAB_LOG_LEVEL` | `INFO` | |

## Testing a *arr setup

1. Add a Torznab indexer in Sonarr/Radarr pointing at `http://host:port/api`.
2. Set the indexer's `apikey` if `STREMIO_TORZNAB_API_KEY` is set.
3. Test search — Sonarr will hit `/api?t=caps` first, then `t=tvsearch` against IMDb/TVDb IDs that came from the metadata agent.

## Known quirks (worth knowing for future debugging)

- Sonarr/Radarr hard-code `<enclosure>` type `application/x-bittorrent`. They will fall back to `magneturl` attribute if no enclosure. We always emit BOTH (`<link>` + `infohash`/`magneturl` attribute) for maximum compatibility.
- Stremio `stream.id` may be a string with sub-fields like `tt{id}:{season}:{episode}`. We split these.
- Stremio `name`/`description` are user-facing labels with emoji and `⟨...⟩` decorations. The "clean" filename comes from `behaviorHints.filename`. We prefer that for `<title>`.
- AIOStreams stream `url` may not be the torrent — it can be a StremThru proxy. The torrent hash, when present, is in `videoHash` + filename parse. We follow up investigating `videoHash` decoding later; for now we treat `infoHash` (40 hex) as the gold standard, and fall back to constructing a magnet from `videoHash` only if it's a 40-char lowercase hex string.
- SteamID/parse fallbacks: even if `behaviorHints.filename` is missing, the `description` usually has a clean human filename embedded.
