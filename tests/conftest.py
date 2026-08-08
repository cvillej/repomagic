from __future__ import annotations

from collections.abc import Generator

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from repomagic.config import load_settings
from repomagic.shapeup.db import create_db_engine


@pytest.fixture(scope="session")
def database_url() -> str:
    settings = load_settings()
    engine = create_db_engine(settings.database_url)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        pytest.skip(f"Postgres not available: {exc}")
    return settings.database_url


@pytest.fixture
def shapeup_session(database_url: str) -> Generator[Session, None, None]:
    """Transactional Shape Up session — always rolls back (never mutates planning DB)."""
    engine = create_db_engine(database_url)
    connection = engine.connect()
    transaction = connection.begin()
    session = sessionmaker(bind=connection, autoflush=False, autocommit=False)()
    try:
        yield session
        session.flush()
    finally:
        session.close()
        transaction.rollback()
        connection.close()
        engine.dispose()


@pytest.fixture
def inventory_session(database_url: str) -> Generator[Session, None, None]:
    """Transactional inventory session — always rolls back (never mutates inventory DB)."""
    engine = create_db_engine(database_url)
    connection = engine.connect()
    transaction = connection.begin()
    session = sessionmaker(bind=connection, autoflush=False, autocommit=False)()
    try:
        yield session
        session.flush()
    finally:
        session.close()
        transaction.rollback()
        connection.close()
        engine.dispose()


@pytest.fixture
def provenance_session(database_url: str) -> Generator[Session, None, None]:
    """Transactional provenance session — always rolls back (never mutates provenance DB)."""
    engine = create_db_engine(database_url)
    connection = engine.connect()
    transaction = connection.begin()
    session = sessionmaker(bind=connection, autoflush=False, autocommit=False)()
    try:
        yield session
        session.flush()
    finally:
        session.close()
        transaction.rollback()
        connection.close()
        engine.dispose()
