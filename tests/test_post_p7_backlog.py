"""Post-P7 track: P12 refine, P16–P19 seed, next conveyor."""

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
from repomagic.shapeup.service import CYCLE7_NAME, CYCLE8_NAME, ShapeUpService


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
        bet.pitch.status = PitchStatus.DONE
    session.flush()


def _reset_cycle7_to_shaped_stopped(session, pitch_external_ids: tuple[str, ...]) -> None:
    """Undo committed IN_PROGRESS leakage so idempotency tests start from shaped/STOPPED."""
    for eid in pitch_external_ids:
        pitch = session.scalar(select(Pitch).where(Pitch.external_id == eid))
        if pitch is None or pitch.status == PitchStatus.DONE:
            continue
        pitch.status = PitchStatus.SHAPED
        for bet in session.scalars(
            select(Bet).where(Bet.pitch_id == pitch.id, Bet.decision == BetDecision.BET)
        ).all():
            if bet.cycle.name == CYCLE7_NAME:
                bet.circuit_breaker = CircuitBreaker.STOPPED
    session.flush()


def _labeled_deps(session) -> set[tuple[str, str]]:
    labeled: set[tuple[str, str]] = set()
    for dep in session.scalars(select(PitchDependency)).all():
        p = session.get(Pitch, dep.pitch_id)
        d = session.get(Pitch, dep.depends_on_pitch_id)
        assert p is not None and d is not None
        labeled.add((p.external_id or "", d.external_id or ""))
    return labeled


def test_ensure_post_p7_backlog_idempotent(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    _ensure_plan(svc)
    _reset_cycle7_to_shaped_stopped(
        shapeup_session,
        ("P12", "P13", "P14", "P18", "P19", "P16", "P17"),
    )
    svc.ensure_post_p7_backlog_plan()
    svc.ensure_post_p7_backlog_plan()

    p12 = svc.get_pitch("P12")
    assert p12 is not None
    assert p12.appetite == Appetite.SMALL_BATCH
    assert "operator" in p12.title.lower()
    assert "P16" in (p12.no_gos_md or "")
    assert "P17" in (p12.no_gos_md or "")

    p16 = svc.get_pitch("P16")
    p17 = svc.get_pitch("P17")
    p20 = svc.get_pitch("P20")
    assert p16 is not None and p17 is not None
    # P16 may already be shipped (DONE) in fixture DBs after closeout.
    assert p16.status in {PitchStatus.SHAPED, PitchStatus.DONE}
    assert p17.status in {PitchStatus.SHAPED, PitchStatus.BET, PitchStatus.DONE}
    assert "cross-repo" in p17.title.lower()
    assert "commit-aware" not in p17.title.lower()
    assert "P20" in (p17.no_gos_md or "")
    assert p20 is not None
    assert p20.status in {PitchStatus.SHAPED, PitchStatus.BET, PitchStatus.DONE}
    assert "commit-aware" in p20.title.lower()

    p20_scopes = svc.list_scopes_for_pitch("P20")
    if p20.status != PitchStatus.DONE:
        assert any("contract delta" in s.name for s in p20_scopes)

    deps = _labeled_deps(shapeup_session)
    assert ("P13", "P12") in deps
    assert ("P14", "P13") in deps
    assert ("P18", "P14") in deps
    assert ("P19", "P18") in deps
    assert ("P16", "P19") in deps
    assert ("P17", "P16") in deps
    assert ("P20", "P17") in deps
    assert ("P16", "P12") not in deps
    assert ("P16", "P14") not in deps

    p17_scopes = svc.list_scopes_for_pitch("P17")
    assert any(s.name == "Multi-repo query layer + MCP wiring" for s in p17_scopes)
    obsolete_p17 = [
        s
        for s in p17_scopes
        if s.name == "Index meta + query layer changes"
    ]
    assert not obsolete_p17 or all(s.status == ScopeStatus.CUT for s in obsolete_p17)

    p18 = svc.get_pitch("P18")
    p19 = svc.get_pitch("P19")
    assert p18 is not None and p19 is not None
    assert p18.status == PitchStatus.DONE
    assert p19.status in {PitchStatus.SHAPED, PitchStatus.BET, PitchStatus.DONE}

    barium = svc.get_pitch("H3-barium")
    if barium is not None:
        assert barium.status == PitchStatus.KILLED

    p14 = svc.get_pitch("P14")
    assert p14 is not None
    assert "endgame" in p14.title.lower() or "multi-lang" in p14.title.lower()
    p14_scopes = svc.list_scopes_for_pitch("P14")
    assert any("Lock R4" in s.name for s in p14_scopes)
    obsolete = [
        s
        for s in p14_scopes
        if s.name == "Pin R4/R5/name-collision suite cases"
    ]
    assert not obsolete or all(s.status == ScopeStatus.CUT for s in obsolete)


def _clear_p20_in_progress(shapeup_session) -> None:
    """Stop P20 cycle-8 work from dominating whats_next in isolated tests."""
    cycle8 = shapeup_session.scalar(select(Cycle).where(Cycle.name == CYCLE8_NAME))
    if cycle8 is not None:
        cycle8.phase = CyclePhase.CLOSED
    p20 = shapeup_session.scalar(select(Pitch).where(Pitch.external_id == "P20"))
    if p20 is None:
        return
    for bet in shapeup_session.scalars(
        select(Bet).where(
            Bet.pitch_id == p20.id,
            Bet.decision == BetDecision.BET,
        )
    ).all():
        bet.circuit_breaker = CircuitBreaker.SHIPPED
        for scope in bet.scopes:
            if scope.status not in (ScopeStatus.DONE, ScopeStatus.CUT):
                scope.status = ScopeStatus.DONE
    p20.status = PitchStatus.DONE
    shapeup_session.flush()


def test_whats_next_p12_after_place_bet(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    _ensure_plan(svc)
    _clear_in_progress_bets(shapeup_session)
    _clear_p20_in_progress(shapeup_session)

    # Dependencies for P12 must be done when present.
    for eid in ("P11", "P15"):
        pitch = svc.get_pitch(eid)
        if pitch is not None:
            pitch.status = PitchStatus.DONE

    p12 = svc.get_pitch("P12")
    assert p12 is not None
    p12.status = PitchStatus.SHAPED
    svc.ensure_post_p7_backlog_plan()

    bet = svc.place_bet(
        pitch_external_id="P12",
        cycle_name=CYCLE7_NAME,
        notes="Operator hardening only; scale cut to P16/P17",
    )
    for scope in bet.scopes:
        if scope.status in (ScopeStatus.DONE, ScopeStatus.CUT):
            scope.status = ScopeStatus.UNSTARTED
    cycle7 = shapeup_session.scalar(select(Cycle).where(Cycle.name == CYCLE7_NAME))
    assert cycle7 is not None
    cycle7.phase = CyclePhase.BUILDING
    shapeup_session.flush()

    rec = svc.whats_next()
    assert rec.mode == "building_scopes"
    assert rec.pitch_external_id == "P12"
    assert "P12_ZOEKT_HARDENING" in rec.work


def test_activate_unlocks_only_next_ready_bet(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    _ensure_plan(svc)
    _clear_in_progress_bets(shapeup_session)
    _clear_p20_in_progress(shapeup_session)

    for eid in ("P11", "P15", "P12"):
        pitch = svc.get_pitch(eid)
        if pitch is not None:
            pitch.status = PitchStatus.DONE

    # P12 shipped: mark its cycle-7 bet shipped and scopes done.
    p12 = svc.get_pitch("P12")
    assert p12 is not None
    for bet in shapeup_session.scalars(
        select(Bet).where(Bet.pitch_id == p12.id, Bet.decision == BetDecision.BET)
    ).all():
        bet.circuit_breaker = CircuitBreaker.SHIPPED
        for scope in bet.scopes:
            scope.status = ScopeStatus.DONE
    p12.status = PitchStatus.DONE

    # Reshape later pitches so scope seeding runs, then seed STOPPED bets.
    for eid in ("P13", "P14", "P18", "P19", "P16", "P17"):
        pitch = svc.get_pitch(eid)
        assert pitch is not None
        if pitch.status == PitchStatus.DONE:
            pitch.status = PitchStatus.SHAPED
    shapeup_session.flush()

    svc.ensure_post_p7_backlog_plan()
    _clear_p20_in_progress(shapeup_session)
    for eid in ("P13", "P14", "P18", "P19", "P16", "P17"):
        pitch = svc.get_pitch(eid)
        assert pitch is not None
        bet = svc.ensure_bet_on_cycle(
            pitch_external_id=eid,
            cycle_name=CYCLE7_NAME,
            circuit_breaker=CircuitBreaker.STOPPED,
        )
        for scope in bet.scopes:
            if scope.status in (ScopeStatus.DONE, ScopeStatus.CUT):
                scope.status = ScopeStatus.UNSTARTED
    p13_bet = svc.ensure_bet_on_cycle(
        pitch_external_id="P13",
        cycle_name=CYCLE7_NAME,
        circuit_breaker=CircuitBreaker.STOPPED,
    )
    cycle7 = shapeup_session.scalar(select(Cycle).where(Cycle.name == CYCLE7_NAME))
    assert cycle7 is not None
    cycle7.phase = CyclePhase.BUILDING
    assert p13_bet.scopes, "P13 bet should have scopes after seeding"
    assert p13_bet.circuit_breaker == CircuitBreaker.STOPPED
    assert p13_bet.cycle.phase != CyclePhase.CLOSED
    open_scopes = [s for s in p13_bet.scopes if s.status in (ScopeStatus.UNSTARTED, ScopeStatus.UPHILL, ScopeStatus.DOWNHILL)]
    assert open_scopes, f"P13 needs open scopes, got {[s.status for s in p13_bet.scopes]}"
    shapeup_session.flush()

    from repomagic.shapeup.queries import collect_shaped_ready_pitches, collect_stopped_ready_bets

    stopped = collect_stopped_ready_bets(shapeup_session)
    assert stopped, (
        f"expected stopped bets, shaped={[(p.external_id) for p in collect_shaped_ready_pitches(shapeup_session)]}"
    )
    assert stopped[0].pitch.external_id == "P13"

    rec = svc.whats_next()
    assert rec.mode == "activate_stopped"
    assert rec.pitch_external_id == "P13"

    svc.activate_cycle_bets(CYCLE7_NAME)
    shapeup_session.flush()

    in_progress = [
        b
        for b in shapeup_session.scalars(
            select(Bet).where(Bet.circuit_breaker == CircuitBreaker.IN_PROGRESS)
        ).all()
        if b.cycle.name == CYCLE7_NAME
    ]
    assert len(in_progress) == 1
    assert in_progress[0].pitch.external_id == "P13"

    rec2 = svc.whats_next()
    assert rec2.mode == "building_scopes"
    assert rec2.pitch_external_id == "P13"
