# stremio-torznab

Torznab indexer API that proxies search queries to a Stremio addon (e.g. AIOStreams) so that *arr apps (Sonarr/Radarr/Lidarr) treat the Stremio addon as a torrent indexer.

## Install

```bash
uv sync
```

## Run

```bash
export STREMIO_TORZNAB_ADDON_URL="https://aiostreams…/manifest.json"
export STREMIO_TORZNAB_API_KEY="some-shared-secret"   # optional
uv run fastapi run app/main.py --host 0.0.0.0 --port 8000
```

Server exposes a single endpoint: `/api?t={caps,search,tvsearch,movie,music}`.

## Endpoints

- `GET /api?t=caps` — capability XML used by *arr.
- `GET /api?t=movie&q=…&imdbid=tt1234567&tmdbid=…`
- `GET /api?t=tvsearch&q=…&imdbid=tt1234567&tvdbid=…&tmdbid=…&season=1&ep=2`
- `GET /api?t=search&q=…`
- `GET /api?t=music&q=…`

## License

MIT
