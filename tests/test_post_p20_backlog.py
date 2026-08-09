"""Post-P20 track: P21–P23 seed, next conveyor."""

from sqlalchemy import select

from repomagic.shapeup.models import (
    Appetite,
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
from repomagic.shapeup.service import CYCLE9_NAME, ShapeUpService


def _ensure_plan(svc: ShapeUpService) -> None:
    svc.seed_repomagic_plan()
    svc.apply_plan_audit()
    svc.ensure_default_pitch_dependencies()


def _labeled_deps(session) -> set[tuple[str, str]]:
    labeled: set[tuple[str, str]] = set()
    for dep in session.scalars(select(PitchDependency)).all():
        p = session.get(Pitch, dep.pitch_id)
        d = session.get(Pitch, dep.depends_on_pitch_id)
        assert p is not None and d is not None
        labeled.add((p.external_id or "", d.external_id or ""))
    return labeled


def _ensure_p20_done(session) -> None:
    p20 = session.scalar(select(Pitch).where(Pitch.external_id == "P20"))
    if p20 is None:
        return
    p20.status = PitchStatus.DONE
    for bet in session.scalars(
        select(Bet).where(Bet.pitch_id == p20.id, Bet.decision == BetDecision.BET)
    ).all():
        bet.circuit_breaker = CircuitBreaker.SHIPPED
    session.flush()


def test_ensure_post_p20_backlog_idempotent(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    _ensure_plan(svc)
    _ensure_p20_done(shapeup_session)

    svc.ensure_post_p20_backlog_plan()
    svc.ensure_post_p20_backlog_plan()

    p21 = svc.get_pitch("P21")
    p22 = svc.get_pitch("P22")
    p23 = svc.get_pitch("P23")
    assert p21 is not None and p22 is not None and p23 is not None
    assert p21.appetite == Appetite.SMALL_BATCH
    assert p22.appetite == Appetite.SMALL_BATCH
    assert p23.appetite == Appetite.BIG_BATCH
    assert "IMPORTS" in p21.title
    assert "Labeler" in p22.title
    assert "NestJS" in p23.title

    cycle9 = shapeup_session.scalar(select(Cycle).where(Cycle.name == CYCLE9_NAME))
    assert cycle9 is not None
    assert cycle9.phase == CyclePhase.SHAPING

    deps = _labeled_deps(shapeup_session)
    assert ("P21", "P20") in deps
    assert ("P22", "P21") in deps
    assert ("P23", "P22") in deps

    p21_scopes = svc.list_scopes_for_pitch("P21")
    assert any("GRAPH_SCHEMA" in s.name for s in p21_scopes)
    p22_scopes = svc.list_scopes_for_pitch("P22")
    assert any("Labeler" in s.name for s in p22_scopes)
    p23_scopes = svc.list_scopes_for_pitch("P23")
    assert any("R7" in s.name or "NestJS" in s.name for s in p23_scopes)

    for pitch_id in ("P21", "P22", "P23"):
        bets = [
            b
            for b in shapeup_session.scalars(
                select(Bet).where(Bet.decision == BetDecision.BET)
            ).all()
            if b.pitch.external_id == pitch_id and b.cycle.name == CYCLE9_NAME
        ]
        assert len(bets) == 1
        assert bets[0].circuit_breaker == CircuitBreaker.STOPPED


def test_whats_next_p21_activate_stopped(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    _ensure_plan(svc)
    _ensure_p20_done(shapeup_session)
    svc.ensure_post_p20_backlog_plan()

    rec = svc.whats_next()
    assert rec.mode == "activate_stopped"
    assert rec.pitch_external_id == "P21"
    assert rec.focus_cycle_name == CYCLE9_NAME
    assert "P21" in rec.work
    assert rec.gate is not None
    assert CYCLE9_NAME in rec.gate

    svc.activate_cycle_bets(CYCLE9_NAME)
    shapeup_session.flush()

    rec2 = svc.whats_next()
    assert rec2.mode == "building_scopes"
    assert rec2.pitch_external_id == "P21"
    assert "GRAPH_SCHEMA" in rec2.work or "design note" in rec2.work.lower()
