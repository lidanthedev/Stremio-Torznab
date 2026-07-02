from __future__ import annotations

import logging

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

log = logging.getLogger(__name__)

ENV_PREFIX = "STREMIO_TORZNAB_"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    host: str = "0.0.0.0"
    port: int = 8000

    addon_url: str = Field(
        default="",
        description=(
            "Upstream Stremio addon base URL. Must end with `/manifest.json` or "
            "strip it; the server trims `/manifest.json`."
        ),
    )

    api_key: str = Field(
        default="",
        description="Required apikey from *arr clients; empty disables auth.",
    )

    http_timeout: float = 20.0
    http_connect_timeout: float = 5.0

    title: str = "Stremio Torznab"
    log_level: str = "INFO"

    @field_validator("addon_url")
    @classmethod
    def _normalize_addon_url(cls, v: str) -> str:
        v = v.strip()
        if not v:
            return v
        v = v.rstrip("/")
        suffixes = ("/manifest.json", "/manifest.json/")
        for sfx in suffixes:
            if v.endswith(sfx):
                v = v[: -len(sfx)]
                break
        return v.rstrip("/")

    @field_validator("port")
    @classmethod
    def _check_port(cls, v: int) -> int:
        if not (1 <= v <= 65535):
            raise ValueError(f"port must be 1..65535, got {v}")
        return v

    @property
    def require_api_key(self) -> bool:
        return bool(self.api_key)


def load_settings() -> Settings:
    s = Settings()
    if not s.addon_url:
        log.warning(
            "%sADDON_URL not set. The server will start but every search will "
            "fail until it is configured.",
            ENV_PREFIX,
        )
    return s


def configure_logging(level: str | None = None) -> None:
    import os

    lvl = (level or os.environ.get(f"{ENV_PREFIX}LOG_LEVEL", "INFO")).upper()
    logging.basicConfig(
        level=lvl,
        format="%(asctime)s %(levelname)s %(name)s :: %(message)s",
    )


__all__ = ["ENV_PREFIX", "Settings", "configure_logging", "load_settings"]
