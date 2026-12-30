"""Application settings, read from environment variables or a .env file."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All settings in one place. Each field can be overridden by PAYGUARD_<NAME>."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="PAYGUARD_", extra="ignore")

    database_url: str = "sqlite:///./payguard.db"
    fwc_api_key: SecretStr = SecretStr("")  # SecretStr prints as ******


@lru_cache
def get_settings() -> Settings:
    """Load settings once and reuse them (reading .env on every call would be wasteful)."""
    return Settings()
