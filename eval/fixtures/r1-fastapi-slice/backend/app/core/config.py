"""Application settings — R1 r1-config-settings pressure."""

from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    SQLALCHEMY_DATABASE_URI: str = "sqlite:///./test.db"


settings = Settings()
