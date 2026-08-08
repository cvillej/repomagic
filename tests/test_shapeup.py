from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from repomagic.config import get_settings
from repomagic.shapeup.db import session_scope
from repomagic.shapeup.models import (
    Appetite,
    CircuitBreaker,
    Cycle,
    CyclePhase,
    HillPhase,
    Horizon,
    Pitch,
    PitchStatus,
    Scope,
    ScopeStatus,
)
from repomagic.shapeup.service import ShapeUpService, parse_architecture_done_scope_ids


def test_settings_load_from_env() -> None:
    settings = get_settings()
    assert settings.postgres_user
    assert settings.database_url.startswith("postgresql")


def test_horizons_seeded(shapeup_session) -> None:
    horizons = list(
        shapeup_session.scalars(select(Horizon).order_by(Horizon.code)).all()
    )
    codes = [h.code for h in horizons]
    assert codes == ["H1", "H2", "H3"]


def test_seed_and_status(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    svc.seed_repomagic_plan()

    summary = svc.status()
    assert summary.current_cycle is not None

    p0 = svc.get_pitch("P0")
    assert p0 is not None
    pitches = shapeup_session.scalars(select(Pitch).where(Pitch.external_id == "P0")).all()
    assert len(pitches) == 1


def test_p1_scopes_exist(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    svc.seed_repomagic_plan()
    scopes = svc.list_scopes_for_pitch("P1")
    assert len(scopes) >= 6


def test_activate_cycle_and_ship_bet(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    svc.seed_repomagic_plan()

    cycle_name = "cycle-test-activate-ship"
    existing = shapeup_session.scalar(select(Cycle).where(Cycle.name == cycle_name))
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
    pitch.status = PitchStatus.SHAPED
    shapeup_session.flush()

    svc.activate_cycle_bets(cycle_name)
    cycle = shapeup_session.scalar(select(Cycle).where(Cycle.name == cycle_name))
    assert cycle is not None
    assert cycle.phase == CyclePhase.BUILDING
    assert svc.get_pitch("PT-activate").status == PitchStatus.BET

    bet = svc.get_active_bet("PT-activate")
    assert bet is not None
    assert bet.circuit_breaker == CircuitBreaker.IN_PROGRESS

    shipped = svc.ship_bet("PT-activate", note="test ship")
    assert shipped.circuit_breaker == CircuitBreaker.SHIPPED
    assert svc.get_pitch("PT-activate").status == PitchStatus.DONE


def test_shapeup_session_rolls_back_mutations(database_url: str, shapeup_session) -> None:
    with session_scope(database_url) as session:
        scope = session.get(Scope, 16)
        if scope is None:
            return
        baseline = scope.status

    scope = shapeup_session.get(Scope, 16)
    if scope is None:
        return
    scope.status = ScopeStatus.UNSTARTED
    shapeup_session.flush()

    with session_scope(database_url) as session:
        scope = session.get(Scope, 16)
        assert scope is not None
        assert scope.status == baseline


def test_hill_update_does_not_demote_done_scope(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    svc.seed_repomagic_plan()
    scopes = svc.list_scopes_for_pitch("P3")
    if not scopes:
        return
    scope = scopes[0]
    svc.mark_scope_done(scope.id, note="test closeout")
    svc.record_hill_update(scope_id=scope.id, phase=HillPhase.DOWNHILL, note="late update")
    refreshed = shapeup_session.get(Scope, scope.id)
    assert refreshed is not None
    assert refreshed.status == ScopeStatus.DONE


def test_doctor_detects_decision_without_done(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    svc.seed_repomagic_plan()
    scopes = svc.list_scopes_for_pitch("P3")
    if not scopes:
        return
    scope = scopes[0]
    scope.status = ScopeStatus.UNSTARTED
    svc.record_decision(
        subject_type="scope",
        subject_id=scope.id,
        kind="shaped",
        body_md="test artifact shipped",
    )
    shapeup_session.flush()

    kinds = {finding.kind for finding in svc.doctor()}
    assert "decision_without_done" in kinds


def test_parse_architecture_done_scope_ids() -> None:
    text = """
- ~~MCP path tool (P3 scope 21)~~ → query/
- ~~Thin constructor wiring for interface fields (P3 scope 24)~~ → wiring.py
- Hypothesis name_heuristic edges (P3 scope 25, deferred)
"""
    assert parse_architecture_done_scope_ids(text) == {21, 24}


def test_doctor_detects_docs_done_status_unstarted(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    scope = shapeup_session.get(Scope, 24)
    if scope is None:
        return
    scope.status = ScopeStatus.UNSTARTED
    shapeup_session.flush()

    findings = [f for f in svc.doctor() if f.kind == "docs_done_status_unstarted"]
    assert any(finding.message.startswith("Scope 24") for finding in findings)


def test_close_scope(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    svc.seed_repomagic_plan()
    scopes = svc.list_scopes_for_pitch("P3")
    target = next((s for s in scopes if s.status != ScopeStatus.DONE), None)
    if target is None:
        return
    result = svc.close_scope(
        target.id,
        note="test close",
        decision_kind="shaped",
        decision_body="closed in test",
    )
    assert result.scope.status == ScopeStatus.DONE
    assert result.decision_id is not None
    assert result.next_work
