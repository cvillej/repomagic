import pytest
from sqlalchemy import select, text

from repomagic.config import get_settings, load_settings
from repomagic.shapeup.db import create_db_engine, session_scope
from repomagic.shapeup.models import Horizon, Pitch
from repomagic.shapeup.service import ShapeUpService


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


def test_settings_load_from_env() -> None:
    settings = get_settings()
    assert settings.postgres_user
    assert settings.database_url.startswith("postgresql")


def test_horizons_seeded(database_url: str) -> None:
    with session_scope(database_url) as session:
        horizons = list(session.scalars(select(Horizon).order_by(Horizon.code)).all())
        codes = [h.code for h in horizons]
        assert codes == ["H1", "H2", "H3"]


def test_seed_and_status(database_url: str) -> None:
    with session_scope(database_url) as session:
        svc = ShapeUpService(session)
        svc.seed_repomagic_plan()

        summary = svc.status()
        assert summary.current_cycle is not None
        assert any(b.pitch.external_id == "P0" for b in summary.h1_bets)

        pitches = session.scalars(select(Pitch).where(Pitch.external_id == "P0")).all()
        assert len(pitches) == 1


def test_next_scopes(database_url: str) -> None:
    with session_scope(database_url) as session:
        svc = ShapeUpService(session)
        svc.seed_repomagic_plan()
        items = svc.next_scopes(limit=5)
        assert items
