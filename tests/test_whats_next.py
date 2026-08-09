# Tests start from committed Shape Up DB; helpers must isolate focus state per scenario.

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from repomagic.shapeup.models import (
    Bet,
    BetDecision,
    CircuitBreaker,
    Cycle,
    CyclePhase,
    Pitch,
    PitchDependency,
    PitchStatus,
    ScopeStatus,
)
from repomagic.shapeup.service import ShapeUpService

CYCLE2_NAME = "cycle-2-tracer-shaping"
CYCLE4_NAME = "cycle-4-dual-store-build"


def _ensure_plan(svc: ShapeUpService) -> None:
    svc.seed_repomagic_plan()
    svc.apply_plan_audit()
    svc.ensure_default_pitch_dependencies()


def _clear_in_progress_bets(session) -> None:
    for bet in session.scalars(
        select(Bet).where(Bet.circuit_breaker == CircuitBreaker.IN_PROGRESS)
    ).all():
        bet.circuit_breaker = CircuitBreaker.SHIPPED
        for scope in bet.scopes:
            if scope.status not in (ScopeStatus.DONE, ScopeStatus.CUT):
                scope.status = ScopeStatus.DONE


def _park_post_p7_backlog(session) -> None:
    """Keep P12–P17 from stealing focus in pre-P12 whats_next scenarios."""
    for pitch in session.scalars(
        select(Pitch).where(
            Pitch.external_id.in_(("P12", "P13", "P14", "P18", "P19", "P16", "P17"))
        )
    ).all():
        for bet in pitch.bets:
            if bet.decision != BetDecision.BET:
                continue
            if bet.circuit_breaker in (
                CircuitBreaker.STOPPED,
                CircuitBreaker.IN_PROGRESS,
            ):
                bet.circuit_breaker = CircuitBreaker.SHIPPED
            for scope in bet.scopes:
                if scope.status not in (ScopeStatus.DONE, ScopeStatus.CUT):
                    scope.status = ScopeStatus.DONE
        pitch.status = PitchStatus.DONE
    session.flush()


def _prepare_cycle2_p3_scenario(
    svc: ShapeUpService,
    session,
    *,
    p3_circuit: CircuitBreaker,
) -> Bet:
    svc.close_ephemeral_test_cycles()
    _clear_in_progress_bets(session)
    _park_post_p7_backlog(session)

    cycle2 = session.scalar(select(Cycle).where(Cycle.name == CYCLE2_NAME))
    assert cycle2 is not None
    cycle2.phase = CyclePhase.SHAPING

    for eid in ("P1", "P2"):
        pitch = svc.get_pitch(eid)
        assert pitch is not None
        pitch.status = PitchStatus.DONE

    p3 = svc.get_pitch("P3")
    assert p3 is not None
    p3.status = PitchStatus.SHAPED if p3_circuit == CircuitBreaker.STOPPED else PitchStatus.BET

    bet = svc.ensure_bet_on_cycle(
        pitch_external_id="P3",
        cycle_name=CYCLE2_NAME,
        circuit_breaker=p3_circuit,
    )
    for scope in bet.scopes:
        if scope.status in (ScopeStatus.DONE, ScopeStatus.CUT):
            scope.status = ScopeStatus.UNSTARTED
        elif p3_circuit == CircuitBreaker.IN_PROGRESS:
            scope.status = ScopeStatus.UNSTARTED
    session.flush()
    return bet


def test_default_pitch_dependencies_seeded(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    _ensure_plan(svc)

    labeled: set[tuple[str, str]] = set()
    for dep in shapeup_session.scalars(select(PitchDependency)).all():
        p = shapeup_session.get(Pitch, dep.pitch_id)
        d = shapeup_session.get(Pitch, dep.depends_on_pitch_id)
        assert p is not None and d is not None
        labeled.add((p.external_id or "", d.external_id or ""))

    assert ("P3", "P1") in labeled
    assert ("P3", "P2") in labeled
    assert ("P4", "P3") in labeled


def test_whats_next_activate_p3_when_p1_p2_done(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    _ensure_plan(svc)
    _prepare_cycle2_p3_scenario(svc, shapeup_session, p3_circuit=CircuitBreaker.STOPPED)

    rec = svc.whats_next()
    assert rec.mode == "activate_stopped"
    assert rec.pitch_external_id == "P3"
    assert "MCP tool contract sketch" in rec.work
    assert rec.gate is not None
    assert "cycle activate" in rec.gate
    assert CYCLE2_NAME in rec.gate
    assert "cycle activate" not in rec.work


def test_whats_next_building_scopes_when_in_progress(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    _ensure_plan(svc)
    _prepare_cycle2_p3_scenario(svc, shapeup_session, p3_circuit=CircuitBreaker.IN_PROGRESS)

    rec = svc.whats_next()
    assert rec.mode == "building_scopes"
    assert rec.pitch_external_id == "P3"
    assert rec.scope_id is not None
    assert rec.scopes
    assert "MCP tool contract sketch" in rec.work
    assert rec.gate is None


def test_whats_next_building_scopes_when_p5_in_progress(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    _ensure_plan(svc)
    svc.close_ephemeral_test_cycles()
    _clear_in_progress_bets(shapeup_session)
    _park_post_p7_backlog(shapeup_session)

    p5 = svc.get_pitch("P5")
    assert p5 is not None
    p5.status = PitchStatus.BET
    cycle4 = shapeup_session.scalar(select(Cycle).where(Cycle.name == CYCLE4_NAME))
    assert cycle4 is not None
    cycle4.phase = CyclePhase.BUILDING
    bet = svc.ensure_bet_on_cycle(
        pitch_external_id="P5",
        cycle_name=CYCLE4_NAME,
        circuit_breaker=CircuitBreaker.IN_PROGRESS,
    )
    for scope in bet.scopes:
        if scope.status in (ScopeStatus.DONE, ScopeStatus.CUT):
            scope.status = ScopeStatus.UNSTARTED
    shapeup_session.flush()

    rec = svc.whats_next()
    assert rec.mode == "building_scopes"
    assert rec.pitch_external_id == "P5"
    assert rec.scope_id is not None


def test_whats_next_blocked_when_deps_unmet(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    _ensure_plan(svc)
    svc.close_ephemeral_test_cycles()
    _clear_in_progress_bets(shapeup_session)
    _park_post_p7_backlog(shapeup_session)

    p1 = svc.get_pitch("P1")
    p2 = svc.get_pitch("P2")
    assert p1 is not None and p2 is not None
    p1.status = PitchStatus.SHAPED
    p2.status = PitchStatus.DONE

    p3 = svc.get_pitch("P3")
    assert p3 is not None
    p3.status = PitchStatus.SHAPED
    svc.ensure_bet_on_cycle(
        pitch_external_id="P3",
        cycle_name=CYCLE2_NAME,
        circuit_breaker=CircuitBreaker.STOPPED,
    )
    shapeup_session.flush()

    rec = svc.whats_next()
    assert not (
        rec.mode == "activate_stopped" and rec.pitch_external_id == "P3"
    ), "P3 must not activate while P1 is not DONE"
    assert "P1" in rec.dependency_blockers or rec.mode in (
        "shaping",
        "cooldown_hygiene",
        "idle",
        "place_bet",
        "activate_stopped",
    )


def test_test_cycle_does_not_hide_p3(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    _ensure_plan(svc)
    _prepare_cycle2_p3_scenario(svc, shapeup_session, p3_circuit=CircuitBreaker.STOPPED)

    today = datetime.now(tz=UTC).date()
    name = "cycle-test-noise-focus"
    existing = shapeup_session.scalar(select(Cycle).where(Cycle.name == name))
    if existing is None:
        svc.create_cycle(
            name=name,
            starts_on=today,
            ends_on=today + timedelta(days=7),
            phase=CyclePhase.BUILDING,
            notes="ephemeral test cycle",
        )
    else:
        existing.phase = CyclePhase.BUILDING

    shapeup_session.flush()

    rec = svc.whats_next()
    assert rec.mode == "activate_stopped"
    assert rec.pitch_external_id == "P3"
    assert rec.focus_cycle_name == CYCLE2_NAME

    svc.close_ephemeral_test_cycles()
    closed = shapeup_session.scalar(select(Cycle).where(Cycle.name == name))
    assert closed is not None
    assert closed.phase == CyclePhase.CLOSED
