from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from repomagic.inventory.models import IndexRun, IndexRunStatus, Repo
from repomagic.provenance.db import provenance_session_scope
from repomagic.provenance.models import (
    EdgeConfidence,
    Evidence,
    ResolutionMethod,
    Unresolved,
    UnresolvedReason,
)


def test_provenance_model_round_trip(provenance_session: Session) -> None:
    repo = Repo(
        local_path="/tmp/provenance-example-repo",
        remote_url="https://example.com/provenance.git",
    )
    provenance_session.add(repo)
    provenance_session.flush()

    index_run = IndexRun(
        repo_id=repo.id,
        started_at=datetime(2026, 8, 8, 12, 0, tzinfo=UTC),
        finished_at=datetime(2026, 8, 8, 12, 5, tzinfo=UTC),
        status=IndexRunStatus.SUCCEEDED,
    )
    provenance_session.add(index_run)
    provenance_session.flush()

    edge_id = f"edge:{repo.id}:{index_run.id}:sym:Caller:sym:Callee:cs:main.go:10"
    evidence = Evidence(
        edge_id=edge_id,
        repo_id=repo.id,
        index_run_id=index_run.id,
        from_symbol_id="sym:Caller",
        to_symbol_id="sym:Callee",
        call_site_id="cs:main.go:10",
        import_id="imp:fmt",
        confidence=EdgeConfidence.CONFIDENT,
        method=ResolutionMethod.IMPORT_RESOLVED,
        note="Resolved via import",
        payload={"validator": "v0"},
    )
    provenance_session.add(evidence)

    unresolved = Unresolved(
        repo_id=repo.id,
        index_run_id=index_run.id,
        call_site_id="cs:handler.go:42",
        reason=UnresolvedReason.AMBIGUOUS,
        candidates_considered=3,
        note="Multiple candidates",
    )
    provenance_session.add(unresolved)
    provenance_session.flush()

    provenance_session.refresh(evidence)
    provenance_session.refresh(unresolved)

    assert isinstance(evidence.id, UUID)
    assert evidence.edge_id == edge_id
    assert evidence.confidence is EdgeConfidence.CONFIDENT
    assert evidence.method is ResolutionMethod.IMPORT_RESOLVED
    assert evidence.payload == {"validator": "v0"}
    assert unresolved.reason is UnresolvedReason.AMBIGUOUS
    assert unresolved.candidates_considered == 3


def test_provenance_session_rolls_back_mutations(
    database_url: str,
    provenance_session: Session,
) -> None:
    repo = Repo(local_path="/tmp/provenance-rollback-test-repo")
    provenance_session.add(repo)
    provenance_session.flush()

    index_run = IndexRun(
        repo_id=repo.id,
        started_at=datetime(2026, 8, 8, 12, 0, tzinfo=UTC),
        status=IndexRunStatus.RUNNING,
    )
    provenance_session.add(index_run)
    provenance_session.flush()

    edge_id = f"edge:{repo.id}:{index_run.id}:sym:A:sym:B:cs:rollback.go:1"
    evidence = Evidence(
        edge_id=edge_id,
        repo_id=repo.id,
        index_run_id=index_run.id,
        from_symbol_id="sym:A",
        to_symbol_id="sym:B",
        call_site_id="cs:rollback.go:1",
        confidence=EdgeConfidence.HYPOTHESIS,
        method=ResolutionMethod.NAME_HEURISTIC,
    )
    provenance_session.add(evidence)
    provenance_session.flush()
    evidence_id = evidence.id

    with provenance_session_scope(database_url) as session:
        assert session.get(Evidence, evidence_id) is None

    assert provenance_session.get(Evidence, evidence_id) is not None
    assert (
        provenance_session.scalar(
            select(Evidence).where(Evidence.edge_id == edge_id),
        )
        is not None
    )
