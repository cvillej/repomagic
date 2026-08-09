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
from repomagic.shapeup.audit import (
    audit_shapeup,
    parse_docs_done_scope_ids,
    parse_docs_done_scope_ids_from_root,
    parse_stale_shaping_artifact_scope_ids,
)
from repomagic.shapeup.service import ShapeUpService, parse_architecture_done_scope_ids


def _has_open_real_cycle(session) -> bool:
    cycles = list(session.scalars(select(Cycle)).all())
    return any(
        c.phase != CyclePhase.CLOSED and not c.name.startswith("cycle-test-")
        for c in cycles
    )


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
    if _has_open_real_cycle(shapeup_session):
        assert summary.current_cycle is not None
    else:
        assert summary.current_cycle is None

    p0 = svc.get_pitch("P0")
    assert p0 is not None
    pitches = shapeup_session.scalars(select(Pitch).where(Pitch.external_id == "P0")).all()
    assert len(pitches) == 1

    # Regression: seed + status must not require a focus cycle when all real cycles are closed.
    for cycle in shapeup_session.scalars(select(Cycle)).all():
        if cycle.name.startswith("cycle-test-"):
            continue
        cycle.phase = CyclePhase.CLOSED
    shapeup_session.flush()

    svc.seed_repomagic_plan()
    summary = svc.status()
    assert summary.current_cycle is None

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
- ~~MCP tool families and response shapes (confidence fields) (P3 scope 16)~~ → contract
- ~~Hypothesis name_heuristic edges (P3 scope 25)~~ → resolve.py
"""
    assert parse_architecture_done_scope_ids(text) == {16, 21, 24, 25}


def test_parse_docs_done_scope_ids_stage_ir_format() -> None:
    text = "| ~~P3 scope 23~~ | ~~Go/Python stub interfaces~~ |"
    assert parse_docs_done_scope_ids(text) == {23}


def test_parse_docs_done_scope_ids_architecture_name_map() -> None:
    text = """
- ~~Entry/sink discovery model (heuristics + suite labels) (P3 scope 17)~~ → doc
- ~~Stage interface contracts (IR sketch) (P3 scope 22)~~ → doc
"""
    assert parse_docs_done_scope_ids(text, doc_path="ARCHITECTURE.md") == {17, 22}


def test_parse_stale_shaping_artifact_scope_ids() -> None:
    text = "This is a shaping artifact (P3 scope 16). Implementations come later."
    assert parse_stale_shaping_artifact_scope_ids(text) == {16}


def test_audit_detects_stale_shaping_header(tmp_path, shapeup_session) -> None:
    docs_root = tmp_path / "docs"
    docs_root.mkdir()
    (docs_root / "MCP_TOOL_CONTRACT.md").write_text(
        "This is a shaping artifact (P3 scope 16). Later work.\n",
        encoding="utf-8",
    )
    scope = shapeup_session.get(Scope, 16)
    if scope is None:
        return
    scope.status = ScopeStatus.DONE
    shapeup_session.flush()

    findings = audit_shapeup(shapeup_session, docs_root=docs_root, strict=False)
    stale = [f for f in findings if f.kind == "docs_narrative_stale"]
    assert any(f.scope_id == 16 for f in stale)


def test_list_decisions_filters_by_scope(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    svc.record_decision(
        subject_type="scope",
        subject_id=99,
        kind="built",
        body_md="audit backfill test unique-marker",
    )
    shapeup_session.flush()
    entries = svc.list_decisions(subject_type="scope", subject_id=99)
    assert any(
        e.kind == "built" and e.body_md == "audit backfill test unique-marker"
        for e in entries
    )


def test_doctor_detects_docs_done_status_unstarted(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    scope = shapeup_session.get(Scope, 24)
    if scope is None:
        return
    scope.status = ScopeStatus.UNSTARTED
    shapeup_session.flush()

    findings = [f for f in svc.doctor() if f.kind == "docs_done_status_unclosed"]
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


def test_create_cycle(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    today = datetime.now(tz=UTC).date()
    cycle = svc.create_cycle(
        name="cycle-test-create",
        starts_on=today,
        ends_on=today + timedelta(days=42),
        phase=CyclePhase.SHAPING,
        notes="test create cycle",
    )
    assert cycle.name == "cycle-test-create"
    assert cycle.phase == CyclePhase.SHAPING


def test_set_pitch_horizon(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    pitch = svc.create_pitch(
        external_id="PT-horizon",
        title="Horizon smoke",
        problem="test",
        appetite=Appetite.SMALL_BATCH,
        horizon_code="H2",
        status=PitchStatus.SHAPED,
    )
    assert pitch.horizon.code == "H2"

    updated = svc.set_pitch_horizon("PT-horizon", "H1")
    assert updated.horizon.code == "H1"

    svc.set_pitch_horizon("PT-horizon", "H3")
    restored = svc.get_pitch("PT-horizon")
    assert restored is not None
    assert restored.horizon.code == "H3"
