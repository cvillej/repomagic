import pytest
from sqlalchemy import text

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
