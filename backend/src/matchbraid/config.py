"""Environment configuration with explicit, safe rejection of unsupported modes."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})
_REPO_ROOT = Path(__file__).resolve().parents[3]


class ConfigError(Exception):
    """Configuration rejected at startup. Messages never echo configured values."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    data_mode: Literal["synthetic"] = "synthetic"
    ai_provider: Literal["disabled"] = "disabled"
    app_db: Path
    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    cors_origins: tuple[str, ...] = ("http://127.0.0.1:5173", "http://localhost:5173")
    log_level: Literal["debug", "info", "warning", "error"] = "info"
    max_request_bytes: int = Field(default=65536, ge=1024, le=1048576)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        values = os.environ if env is None else env

        data_mode = values.get("MATCHBRAID_DATA_MODE", "synthetic").strip().lower()
        if data_mode == "grid":
            raise ConfigError(
                "GRID_MODE_DISABLED",
                "Real GRID mode is disabled until the documented real-data validation gate passes.",
            )
        if data_mode != "synthetic":
            raise ConfigError("DATA_MODE_INVALID", "MATCHBRAID_DATA_MODE must be 'synthetic'.")

        ai_provider = values.get("MATCHBRAID_AI_PROVIDER", "disabled").strip().lower()
        if ai_provider != "disabled":
            raise ConfigError(
                "AI_PROVIDER_NOT_IMPLEMENTED",
                "Runtime AI providers are not implemented; MATCHBRAID_AI_PROVIDER must be 'disabled'.",
            )

        api_host = values.get("MATCHBRAID_API_HOST", "127.0.0.1").strip()
        bind_all = values.get("MATCHBRAID_BIND_ALL_INTERFACES", "false").strip().lower() == "true"
        if api_host not in LOOPBACK_HOSTS and not (api_host == "0.0.0.0" and bind_all):  # noqa: S104
            raise ConfigError(
                "API_HOST_NOT_LOOPBACK",
                "The unauthenticated API binds to loopback only. Containers may use 0.0.0.0 with "
                "MATCHBRAID_BIND_ALL_INTERFACES=true behind a loopback-only host port mapping.",
            )

        try:
            api_port = int(values.get("MATCHBRAID_API_PORT", "8000"))
            max_request_bytes = int(values.get("MATCHBRAID_MAX_REQUEST_BYTES", "65536"))
        except ValueError as error:
            raise ConfigError("INTEGER_SETTING_INVALID", "Port and size settings must be integers.") from error

        raw_origins = values.get("MATCHBRAID_CORS_ORIGINS")
        origins = (
            tuple(origin.strip() for origin in raw_origins.split(",") if origin.strip())
            if raw_origins is not None
            else cls.model_fields["cors_origins"].default
        )
        for origin in origins:
            parts = urlsplit(origin)
            if parts.scheme != "http" or parts.hostname not in LOOPBACK_HOSTS or parts.path not in ("", "/"):
                raise ConfigError("CORS_ORIGIN_NOT_LOOPBACK", "CORS origins must be loopback http origins.")

        app_db = Path(values.get("MATCHBRAID_APP_DB", str(_REPO_ROOT / ".local" / "app" / "matchbraid.sqlite")))
        app_db = app_db.expanduser()
        # Relative paths resolve against the repository root, not the process working directory.
        app_db = (app_db if app_db.is_absolute() else _REPO_ROOT / app_db).resolve()
        inside_repository = _is_repository_checkout(_REPO_ROOT) and app_db.is_relative_to(_REPO_ROOT)
        if inside_repository and not app_db.is_relative_to(_REPO_ROOT / ".local"):
            raise ConfigError(
                "APP_DB_LOCATION_REJECTED",
                "Inside the repository the application database must live under the ignored .local/ directory.",
            )

        try:
            return cls(
                data_mode="synthetic",
                ai_provider="disabled",
                app_db=app_db,
                api_host=api_host,
                api_port=api_port,
                cors_origins=origins,
                log_level=values.get("MATCHBRAID_LOG_LEVEL", "info").strip().lower(),  # type: ignore[arg-type]
                max_request_bytes=max_request_bytes,
            )
        except ValueError as error:
            raise ConfigError("SETTING_INVALID", "A MATCHBRAID_* setting is outside its allowed range.") from error


def _is_repository_checkout(root: Path) -> bool:
    return (root / "AGENTS.md").is_file() and (root / "backend").is_dir()
