"""Database settings shared by SQLAlchemy and Alembic."""

from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, Engine, create_engine


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_prefix="POSTGRES_",
        extra="ignore",
        hide_input_in_errors=True,
    )

    host: str = "127.0.0.1"
    port: int = Field(default=5432, ge=1, le=65535)
    db: str = "spi_db"
    user: str = "spi_agent"
    password: SecretStr = Field(min_length=1)

    @property
    def url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.user,
            password=self.password.get_secret_value(),
            host=self.host,
            port=self.port,
            database=self.db,
        )


def get_engine() -> Engine:
    return create_engine(DatabaseSettings().url, pool_pre_ping=True)
