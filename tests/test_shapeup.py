from sqlalchemy import select

from repomagic.config import get_settings
from repomagic.shapeup.db import session_scope
from repomagic.shapeup.models import CircuitBreaker, CyclePhase, Horizon, Pitch, PitchStatus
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


def test_activate_cycle_and_ship_bet(database_url: str) -> None:
    from datetime import UTC, datetime, timedelta

    from repomagic.shapeup.models import Appetite, Cycle

    with session_scope(database_url) as session:
        svc = ShapeUpService(session)
        svc.seed_repomagic_plan()

        cycle_name = "cycle-test-activate-ship"
        existing = session.scalar(select(Cycle).where(Cycle.name == cycle_name))
        if existing is None:
            today = datetime.now(tz=UTC).date()
            svc.create_cycle(
                name=cycle_name,
                starts_on=today,
                ends_on=today + timedelta(days=7),
                phase=CyclePhase.SHAPING,
                notes="ephemeral test cycle",
            )

        pitch = svc.get_pitch("PT-activate")
        if pitch is None:
            pitch = svc.create_pitch(
                external_id="PT-activate",
                title="Activate/ship smoke",
                problem="test",
                appetite=Appetite.SMALL_BATCH,
                horizon_code="H1",
                status=PitchStatus.SHAPED,
            )

        svc.ensure_bet_on_cycle(
            pitch_external_id="PT-activate",
            cycle_name=cycle_name,
            circuit_breaker=CircuitBreaker.STOPPED,
        )
        # ensure pitch not already shipped from prior run
        pitch.status = PitchStatus.SHAPED
        session.flush()

        svc.activate_cycle_bets(cycle_name)
        cycle = session.scalar(select(Cycle).where(Cycle.name == cycle_name))
        assert cycle is not None
        assert cycle.phase == CyclePhase.BUILDING
        assert svc.get_pitch("PT-activate").status == PitchStatus.BET

        bet = svc.get_active_bet("PT-activate")
        assert bet is not None
        assert bet.circuit_breaker == CircuitBreaker.IN_PROGRESS

        shipped = svc.ship_bet("PT-activate", note="test ship")
        assert shipped.circuit_breaker == CircuitBreaker.SHIPPED
        assert svc.get_pitch("PT-activate").status == PitchStatus.DONE
