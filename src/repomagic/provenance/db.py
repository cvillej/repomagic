from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy.orm import Session, sessionmaker

from repomagic.shapeup.db import create_db_engine, create_session_factory, get_database_url


def create_provenance_session_factory(database_url: str | None = None) -> sessionmaker[Session]:
    return create_session_factory(database_url)


@contextmanager
def provenance_session_scope(database_url: str | None = None) -> Generator[Session, None, None]:
    factory = create_provenance_session_factory(database_url)
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


__all__ = [
    "create_db_engine",
    "create_provenance_session_factory",
    "get_database_url",
    "provenance_session_scope",
]
