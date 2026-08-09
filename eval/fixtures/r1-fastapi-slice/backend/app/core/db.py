"""Database engine wired from settings."""

from __future__ import annotations

from sqlmodel import create_engine

from app.core.config import settings

engine = create_engine(str(settings.SQLALCHEMY_DATABASE_URI))
