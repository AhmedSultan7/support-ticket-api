"""Application configuration, loaded from environment variables or a .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# The .env file lives in the project root. Using an absolute path means the app,
# Alembic and the tests all find it no matter which directory you run them from.
PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # Real environment variables take priority over values in the .env file.
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",  # .env also holds POSTGRES_* values that only Docker Compose reads
    )

    database_url: str
    # Short timeout so a missing database fails fast instead of hanging requests.
    db_connect_timeout_seconds: int = Field(default=3, ge=1, le=30)

    @field_validator("database_url")
    @classmethod
    def require_psycopg_driver(cls, value: str) -> str:
        # A plain "postgresql://" URL makes SQLAlchemy look for the older psycopg2
        # driver, which this project does not install. Fail with a clear message.
        if not value.startswith("postgresql+psycopg://"):
            raise ValueError("DATABASE_URL must start with 'postgresql+psycopg://'")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
