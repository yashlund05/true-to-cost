"""Frozen AppConfig interface for True-To-Cost (ADR-009).

Owned exclusively by backend-api (AGENT-02/06). All other modules consume
`AppConfig` via `get_config()` without redefining environment loading.
No model IDs or secrets are hardcoded in business logic.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

_REPO_ROOT = Path(__file__).resolve().parents[2]
_PLACEHOLDER_KEYS = frozenset(
    {
        "",
        "your-gemini-api-key-here",
        "replace-with-cryptographically-random-secret",
    }
)


class AppConfig(BaseSettings):
    """Immutable, environment-backed application configuration."""

    model_config = SettingsConfigDict(
        env_file=str(_REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        frozen=True,
    )

    # Runtime environment
    app_env: Literal["development", "staging", "production"] = Field(
        default="development", alias="APP_ENV"
    )
    app_version: str = Field(default="0.1.0", alias="APP_VERSION")
    port: int = Field(default=8080, ge=1, le=65535, alias="PORT")
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        alias="CORS_ORIGINS",
    )

    # Security & session policy
    session_secret: str = Field(default="", alias="SESSION_SECRET")
    session_cookie_name: str = Field(default="ttc_session", alias="SESSION_COOKIE_NAME")
    session_ttl_hours: int = Field(default=24, ge=1, le=168, alias="SESSION_TTL_HOURS")

    # Upload limits
    max_upload_mb: int = Field(default=10, ge=1, le=50, alias="MAX_UPLOAD_MB")
    max_files_per_request: int = Field(
        default=5, ge=1, le=20, alias="MAX_FILES_PER_REQUEST"
    )

    # Gemini API configuration — model IDs MUST be provided via env vars (ADR-006)
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    gemini_model_extraction: str = Field(default="", alias="GEMINI_MODEL_EXTRACTION")
    gemini_model_drafting: str = Field(default="", alias="GEMINI_MODEL_DRAFTING")
    gemini_timeout_seconds: int = Field(
        default=45, ge=5, le=120, alias="GEMINI_TIMEOUT_SECONDS"
    )

    # Storage & persistence (ADR-008)
    storage_mode: Literal["memory", "local", "gcp", "firestore_gcs"] = Field(
        default="memory", alias="STORAGE_MODE"
    )
    local_storage_dir: str = Field(default="", alias="LOCAL_STORAGE_DIR")
    gcs_bucket: str = Field(default="", alias="GCS_BUCKET")
    firestore_database: str = Field(default="(default)", alias="FIRESTORE_DATABASE")

    # Demo fallback control (ADR-008)
    demo_fallback_enabled: bool = Field(default=True, alias="DEMO_FALLBACK_ENABLED")

    # Retention policies
    case_retention_days: int = Field(
        default=30, ge=1, le=365, alias="CASE_RETENTION_DAYS"
    )
    sample_retention_hours: int = Field(
        default=24, ge=1, le=168, alias="SAMPLE_RETENTION_HOURS"
    )

    # Static frontend & synthetic data directories
    static_dir: str = Field(default="", alias="STATIC_DIR")
    synthetic_data_dir: str = Field(default="", alias="SYNTHETIC_DATA_DIR")

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def gemini_configured(self) -> bool:
        return (
            self.gemini_api_key.strip() not in _PLACEHOLDER_KEYS
            and bool(self.gemini_model_extraction.strip())
        )

    @property
    def effective_storage_mode(self) -> str:
        if self.storage_mode in ("gcp", "firestore_gcs"):
            return "firestore_gcs"
        return self.storage_mode

    @property
    def cors_origin_list(self) -> list[str]:
        # Never allow wildcard because allow_credentials=True is always enabled
        return [
            o.strip()
            for o in self.cors_origins.split(",")
            if o.strip() and o.strip() != "*"
        ]

    def resolve_static_dir(self) -> Path:
        if self.static_dir.strip():
            return Path(self.static_dir)
        return _REPO_ROOT / "frontend" / "dist"

    def resolve_synthetic_data_dir(self) -> Path:
        if self.synthetic_data_dir.strip():
            return Path(self.synthetic_data_dir)
        return _REPO_ROOT / "data" / "synthetic"

    def resolve_local_storage_dir(self) -> Path:
        if self.local_storage_dir.strip():
            return Path(self.local_storage_dir)
        return _REPO_ROOT / "backend" / ".local_storage"


@lru_cache(maxsize=1)
def get_config() -> AppConfig:
    """Return the cached singleton AppConfig instance."""
    cfg = AppConfig()
    if cfg.is_production and cfg.effective_storage_mode == "memory":
        logger.warning(
            "Running with APP_ENV=%s and STORAGE_MODE=%s: in-memory state is per instance; "
            "deploy Cloud Run with --max-instances=1 until a shared storage backend is verified.",
            cfg.app_env,
            cfg.storage_mode,
        )
    return cfg


def clear_config_cache() -> None:
    """Clear cached configuration (intended for test isolation)."""
    get_config.cache_clear()
