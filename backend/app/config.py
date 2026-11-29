"""App settings, read from environment variables (or backend/.env)."""

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.db.engine import normalize_database_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://worthit:worthit@localhost:5432/worthit"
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

    @field_validator("database_url")
    @classmethod
    def _normalize_database_url(cls, v: str) -> str:
        return normalize_database_url(v)


@lru_cache
def get_settings() -> Settings:
    return Settings()
