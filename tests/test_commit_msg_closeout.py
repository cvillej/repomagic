from __future__ import annotations

from datetime import UTC, datetime, timedelta

from repomagic.shapeup.commit_msg import commit_subject, parse_closes_scope_ids
from repomagic.shapeup.models import Appetite, CircuitBreaker, CyclePhase, PitchStatus, ScopeStatus
from repomagic.shapeup.service import ShapeUpService


def test_parse_closes_scope_ids_single() -> None:
    message = "Add feature\n\nCloses-Scope: 41\n"
    assert parse_closes_scope_ids(message) == [41]


def test_parse_closes_scope_ids_multiple_deduped() -> None:
    message = "Ship scopes\n\nCloses-Scope: 41\nCloses-Scope: 42\nCloses-Scope: 41\n"
    assert parse_closes_scope_ids(message) == [41, 42]


def test_parse_closes_scope_ids_case_insensitive() -> None:
    message = "Ship\n\ncloses-scope: 7\n"
    assert parse_closes_scope_ids(message) == [7]


def test_parse_closes_scope_ids_none() -> None:
    assert parse_closes_scope_ids("chore: docs only\n") == []


def test_commit_subject() -> None:
    assert commit_subject("Add ingest hook\n\nBody") == "Add ingest hook"
    assert commit_subject("\n\n") == "Scope closeout from commit."


def test_close_scopes_from_commit_message_closes_unstarted(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    svc.seed_repomagic_plan()

    today = datetime.now(tz=UTC).date()
    cycle_name = "cycle-test-commit-close"
    svc.create_cycle(
        name=cycle_name,
        starts_on=today,
        ends_on=today + timedelta(days=7),
        phase=CyclePhase.BUILDING,
        notes="ephemeral test cycle",
    )
    svc.create_pitch(
        external_id="PT-commit-close",
        title="Commit close smoke",
        problem="test",
        appetite=Appetite.SMALL_BATCH,
        horizon_code="H1",
        status=PitchStatus.BET,
    )
    svc.ensure_bet_on_cycle(
        pitch_external_id="PT-commit-close",
        cycle_name=cycle_name,
        circuit_breaker=CircuitBreaker.IN_PROGRESS,
    )
    scope = svc.add_scope(
        pitch_external_id="PT-commit-close",
        name="Commit-close scope",
        description="ephemeral",
        sort_order=1,
    )
    assert scope.status == ScopeStatus.UNSTARTED

    message = f"Ship commit-close scope\n\nCloses-Scope: {scope.id}\n"
    results = svc.close_scopes_from_commit_message(message)
    assert len(results) == 1
    assert results[0].closed is True
    assert results[0].scope_id == scope.id
    assert results[0].decision_id is not None

    refreshed = shapeup_session.get(type(scope), scope.id)
    assert refreshed is not None
    assert refreshed.status == ScopeStatus.DONE


def test_close_scopes_from_commit_message_idempotent(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    svc.seed_repomagic_plan()

    today = datetime.now(tz=UTC).date()
    cycle_name = "cycle-test-commit-close-idempotent"
    svc.create_cycle(
        name=cycle_name,
        starts_on=today,
        ends_on=today + timedelta(days=7),
        phase=CyclePhase.BUILDING,
        notes="ephemeral test cycle",
    )
    svc.create_pitch(
        external_id="PT-commit-close-idempotent",
        title="Commit close idempotent",
        problem="test",
        appetite=Appetite.SMALL_BATCH,
        horizon_code="H1",
        status=PitchStatus.BET,
    )
    svc.ensure_bet_on_cycle(
        pitch_external_id="PT-commit-close-idempotent",
        cycle_name=cycle_name,
        circuit_breaker=CircuitBreaker.IN_PROGRESS,
    )
    scope = svc.add_scope(
        pitch_external_id="PT-commit-close-idempotent",
        name="Idempotent scope",
        description="ephemeral",
        sort_order=1,
    )

    message = f"Ship idempotent scope\n\nCloses-Scope: {scope.id}\n"
    first = svc.close_scopes_from_commit_message(message)
    second = svc.close_scopes_from_commit_message(message)

    assert first[0].closed is True
    assert second[0].closed is False


def test_close_scopes_from_commit_message_unknown_scope(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    svc.seed_repomagic_plan()

    try:
        svc.close_scopes_from_commit_message("bad\n\nCloses-Scope: 999999\n")
    except ValueError as exc:
        assert "Unknown scope" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_close_scopes_from_commit_message_no_trailer(shapeup_session) -> None:
    svc = ShapeUpService(shapeup_session)
    svc.seed_repomagic_plan()
    assert svc.close_scopes_from_commit_message("docs only\n") == []
