from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from repomagic.shapeup.db import session_scope
from repomagic.shapeup.models import (
    Bet,
    CircuitBreaker,
    Cycle,
    CyclePhase,
    Pitch,
    PitchDependency,
    PitchStatus,
    ScopeStatus,
)
from repomagic.shapeup.service import ShapeUpService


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


def test_default_pitch_dependencies_seeded(database_url: str) -> None:
    with session_scope(database_url) as session:
        svc = ShapeUpService(session)
        _ensure_plan(svc)

        labeled: set[tuple[str, str]] = set()
        for dep in session.scalars(select(PitchDependency)).all():
            p = session.get(Pitch, dep.pitch_id)
            d = session.get(Pitch, dep.depends_on_pitch_id)
            assert p is not None and d is not None
            labeled.add((p.external_id or "", d.external_id or ""))

        assert ("P3", "P1") in labeled
        assert ("P3", "P2") in labeled
        assert ("P4", "P3") in labeled


def test_whats_next_activate_p3_when_p1_p2_done(database_url: str) -> None:
    with session_scope(database_url) as session:
        svc = ShapeUpService(session)
        _ensure_plan(svc)
        svc.close_ephemeral_test_cycles()
        _clear_in_progress_bets(session)

        for eid in ("P1", "P2"):
            pitch = svc.get_pitch(eid)
            assert pitch is not None
            pitch.status = PitchStatus.DONE

        p3 = svc.get_pitch("P3")
        assert p3 is not None
        p3.status = PitchStatus.SHAPED
        bet = svc.ensure_bet_on_cycle(
            pitch_external_id="P3",
            cycle_name="cycle-2-tracer-shaping",
            circuit_breaker=CircuitBreaker.STOPPED,
        )
        for scope in bet.scopes:
            if scope.status in (ScopeStatus.DONE, ScopeStatus.CUT):
                scope.status = ScopeStatus.UNSTARTED
        session.flush()

        rec = svc.whats_next()
        assert rec.mode == "activate_stopped"
        assert rec.pitch_external_id == "P3"
        assert "MCP tool contract sketch" in rec.work
        assert rec.gate is not None
        assert "cycle activate" in rec.gate
        assert "cycle-2-tracer-shaping" in rec.gate
        assert "cycle activate" not in rec.work


def test_whats_next_building_scopes_when_in_progress(database_url: str) -> None:
    with session_scope(database_url) as session:
        svc = ShapeUpService(session)
        _ensure_plan(svc)

        bet = svc.ensure_bet_on_cycle(
            pitch_external_id="P3",
            cycle_name="cycle-2-tracer-shaping",
            circuit_breaker=CircuitBreaker.IN_PROGRESS,
        )
        p3 = svc.get_pitch("P3")
        assert p3 is not None
        p3.status = PitchStatus.BET
        for scope in bet.scopes:
            scope.status = ScopeStatus.UNSTARTED
        session.flush()

        rec = svc.whats_next()
        assert rec.mode == "building_scopes"
        assert rec.pitch_external_id == "P3"
        assert rec.scope_id is not None
        assert rec.scopes
        assert "MCP tool contract sketch" in rec.work
        assert rec.gate is None


def test_whats_next_blocked_when_deps_unmet(database_url: str) -> None:
    with session_scope(database_url) as session:
        svc = ShapeUpService(session)
        _ensure_plan(svc)
        svc.close_ephemeral_test_cycles()
        _clear_in_progress_bets(session)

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
            cycle_name="cycle-2-tracer-shaping",
            circuit_breaker=CircuitBreaker.STOPPED,
        )
        session.flush()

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


def test_test_cycle_does_not_hide_p3(database_url: str) -> None:
    with session_scope(database_url) as session:
        svc = ShapeUpService(session)
        _ensure_plan(svc)
        _clear_in_progress_bets(session)

        today = datetime.now(tz=UTC).date()
        name = "cycle-test-noise-focus"
        existing = session.scalar(select(Cycle).where(Cycle.name == name))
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

        for eid in ("P1", "P2"):
            pitch = svc.get_pitch(eid)
            assert pitch is not None
            pitch.status = PitchStatus.DONE

        p3 = svc.get_pitch("P3")
        assert p3 is not None
        p3.status = PitchStatus.SHAPED
        bet = svc.ensure_bet_on_cycle(
            pitch_external_id="P3",
            cycle_name="cycle-2-tracer-shaping",
            circuit_breaker=CircuitBreaker.STOPPED,
        )
        for scope in bet.scopes:
            if scope.status in (ScopeStatus.DONE, ScopeStatus.CUT):
                scope.status = ScopeStatus.UNSTARTED
        session.flush()

        rec = svc.whats_next()
        assert rec.mode == "activate_stopped"
        assert rec.pitch_external_id == "P3"
        assert rec.focus_cycle_name == "cycle-2-tracer-shaping"

        svc.close_ephemeral_test_cycles()
        closed = session.scalar(select(Cycle).where(Cycle.name == name))
        assert closed is not None
        assert closed.phase == CyclePhase.CLOSED
