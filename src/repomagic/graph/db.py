"""Neo4j driver and session helpers."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from functools import lru_cache

from neo4j import Driver, GraphDatabase, Session

from repomagic.config import Settings, get_settings


@lru_cache
def create_neo4j_driver(
    bolt_uri: str | None = None,
    user: str | None = None,
    password: str | None = None,
) -> Driver:
    settings = get_settings()
    return GraphDatabase.driver(
        bolt_uri or settings.neo4j_bolt_uri,
        auth=(user or settings.neo4j_user, password or settings.neo4j_password),
    )


@contextmanager
def neo4j_session(
    *,
    settings: Settings | None = None,
    driver: Driver | None = None,
) -> Generator[Session, None, None]:
    """Yield a Neo4j session; closes driver when this context created it."""
    owns_driver = driver is None
    active_driver = driver or create_neo4j_driver()
    try:
        with active_driver.session() as session:
            yield session
    finally:
        if owns_driver:
            active_driver.close()


def reset_neo4j_driver_cache() -> None:
    create_neo4j_driver.cache_clear()


__all__ = [
    "create_neo4j_driver",
    "neo4j_session",
    "reset_neo4j_driver_cache",
]
