from sqlalchemy import select

from repomagic.config import get_settings
from repomagic.shapeup.db import session_scope
from repomagic.shapeup.models import Horizon, Pitch
from repomagic.shapeup.service import ShapeUpService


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

        p0 = svc.get_pitch("P0")
        assert p0 is not None
        pitches = session.scalars(select(Pitch).where(Pitch.external_id == "P0")).all()
        assert len(pitches) == 1


def test_p1_scopes_exist(database_url: str) -> None:
    with session_scope(database_url) as session:
        svc = ShapeUpService(session)
        scopes = svc.list_scopes_for_pitch("P1")
        assert len(scopes) >= 6
