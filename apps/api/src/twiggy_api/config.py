"""Runtime settings loaded from environment / .env."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../../.env", ".env"), extra="ignore")

    database_url: str = "sqlite+aiosqlite:///./twiggy.db"
    jwt_secret: str = "dev-only-change-me-dev-only-change-me"  # overridden in prod
    jwt_ttl_hours: int = 24 * 7
    confirmation_ttl_seconds: int = 600
    high_value_threshold_inr: int = 2000
    # Order simulator: simulated minutes per real minute (10 => a 40 min order completes in 4 min).
    sim_speed: float = 10.0
    # Off lets reviewers order at any hour; the is_open flag (closed restaurants) is always enforced.
    enforce_opening_hours: bool = True
    gemini_api_key: str = ""


DEV_SECRET = "dev-only-change-me-dev-only-change-me"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.database_url.startswith("postgres") and (
        settings.jwt_secret == DEV_SECRET or len(settings.jwt_secret) < 32
    ):
        raise RuntimeError("Set JWT_SECRET to 32+ random bytes before running against Postgres.")
    return settings
