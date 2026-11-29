"""App settings, read from environment variables, then backend/.env, then the repo-root .env.local.

`neon env pull` (also run by `neon deploy` and `neon checkout`) writes DATABASE_URL and
DATABASE_URL_UNPOOLED into the repo-root .env.local. backend/.env is for local overrides.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.db.engine import normalize_database_url

_BACKEND_DIR = Path(__file__).resolve().parent.parent
_REPO_ROOT = _BACKEND_DIR.parent


class Settings(BaseSettings):
    # Later files win: backend/.env overrides what Neon pulled into .env.local
    model_config = SettingsConfigDict(
        env_file=(_REPO_ROOT / ".env.local", _BACKEND_DIR / ".env"), extra="ignore"
    )

    database_url: str = "postgresql+asyncpg://worthit:worthit@localhost:5432/worthit"  # pooled, for the app
    database_url_unpooled: str | None = None  # direct, for migrations and pg_dump

    @property
    def migration_database_url(self) -> str:
        return self.database_url_unpooled or self.database_url

    anthropic_api_key: str | None = None  # None: SDK falls back to its own credential chain

    # Models (design §6)
    sonnet_model: str = "claude-sonnet-5-5"
    haiku_model: str = "claude-haiku-5-5"
    llm_timeout_s: float = 60.0
    llm_max_retries: int = 2

    # Input Guard (design §3.1, §9)
    max_message_chars: int = 2000
    messages_per_minute: int = 10

    # Shopee Adapter (design §3.11, §9)
    shopee_base_url: str = "https://shopee.vn"
    shopee_cache_ttl_hours: int = 24
    shopee_max_concurrency: int = 3
    shopee_min_interval_ms: int = 300
    shopee_block_threshold: int = 3

    # Runs (design §5, §9)
    run_timeout_s: float = 60.0
    max_concurrent_runs: int = 10

    # OAuth token encryption key (Fernet, urlsafe base64, 32 bytes)
    oauth_token_key: str | None = None

    @field_validator("database_url", "database_url_unpooled")
    @classmethod
    def _normalize_database_url(cls, v: str | None) -> str | None:
        return normalize_database_url(v) if v else v


@lru_cache
def get_settings() -> Settings:
    return Settings()
