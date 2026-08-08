from __future__ import annotations

from collections.abc import Generator

import pytest
from neo4j import Session
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from repomagic.config import load_settings
from repomagic.graph.db import create_neo4j_driver, reset_neo4j_driver_cache
from repomagic.graph.schema import apply_graph_schema
from repomagic.graph.writers import delete_repo_structure
from repomagic.ingest import ingest_repo
from repomagic.inventory.models import File, IndexRun, IndexRunStatus, Repo, Symbol
from repomagic.provenance.models import Evidence

CONTROL_FILE = "eval/fixtures/same-file-chain/chain.go"
REPO_KEY = "eval/fixtures/same-file-chain"


@pytest.fixture(scope="session")
def neo4j_bolt_uri() -> str:
    settings = load_settings()
    driver = create_neo4j_driver()
    try:
        driver.verify_connectivity()
    except Exception as exc:
        pytest.skip(f"Neo4j not available: {exc}")
    finally:
        driver.close()
        reset_neo4j_driver_cache()
    return settings.neo4j_bolt_uri


@pytest.fixture
def neo4j_session(neo4j_bolt_uri: str) -> Generator[Session, None, None]:
    driver = create_neo4j_driver(bolt_uri=neo4j_bolt_uri)
    with driver.session() as session:
        apply_graph_schema(session)
        yield session
    driver.close()
    reset_neo4j_driver_cache()


@pytest.fixture
def ingest_cleanup(neo4j_session: Session) -> Generator[list[int], None, None]:
    repo_ids: list[int] = []
    yield repo_ids
    for repo_id in repo_ids:
        delete_repo_structure(neo4j_session, repo_id)


def _assert_same_file_chain_inventory(
    pg_session: OrmSession,
    *,
    repo_id: int,
    index_run_id: int,
) -> None:
    file_row = pg_session.scalar(
        select(File).where(File.repo_id == repo_id, File.path == CONTROL_FILE)
    )
    assert file_row is not None
    assert file_row.language == "go"
    assert file_row.index_run_id == index_run_id

    symbol_names = {
        row.name
        for row in pg_session.scalars(
            select(Symbol).where(
                Symbol.index_run_id == index_run_id,
            )
        )
    }
    assert symbol_names == {"Entry", "Mid", "SinkDB"}


def _assert_same_file_chain_structure(
    neo4j_session: Session,
    pg_session: OrmSession,
    *,
    repo_id: int,
    index_run_id: int,
) -> None:
    symbol_rows = neo4j_session.run(
        """
        MATCH (s:Symbol {repo_id: $repo_id})
        RETURN s.symbol_id AS symbol_id, s.is_entry AS is_entry, s.is_sink AS is_sink
        ORDER BY s.symbol_id
        """,
        repo_id=repo_id,
    ).data()
    assert len(symbol_rows) == 3
    assert any(
        row["symbol_id"] == "sym:samefilechain.Entry" and row["is_entry"] for row in symbol_rows
    )
    assert any(
        row["symbol_id"] == "sym:samefilechain.SinkDB" and row["is_sink"] for row in symbol_rows
    )

    call_rows = neo4j_session.run(
        """
        MATCH (from:Symbol {repo_id: $repo_id})-[r:CALLS]->(to:Symbol)
        WHERE r.repo_id = $repo_id AND r.index_run_id = $index_run_id
        RETURN from.symbol_id AS from_symbol_id,
               to.symbol_id AS to_symbol_id,
               r.evidence_id AS evidence_id
        ORDER BY r.call_site_id
        """,
        repo_id=repo_id,
        index_run_id=index_run_id,
    ).data()
    assert len(call_rows) == 2
    by_from = {row["from_symbol_id"]: row for row in call_rows}
    assert by_from["sym:samefilechain.Entry"]["to_symbol_id"] == "sym:samefilechain.Mid"
    assert by_from["sym:samefilechain.Mid"]["to_symbol_id"] == "sym:samefilechain.SinkDB"

    evidence_rows = pg_session.scalars(
        select(Evidence).where(
            Evidence.repo_id == repo_id,
            Evidence.index_run_id == index_run_id,
        )
    ).all()
    assert len(evidence_rows) == 2
    evidence_ids = {str(row.id) for row in evidence_rows}
    assert {row["evidence_id"] for row in call_rows} == evidence_ids


def test_dual_store_ingest_same_file_chain(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingest_cleanup: list[int],
) -> None:
    result = ingest_repo(
        REPO_KEY,
        pg_session=inventory_session,
        neo4j_session=neo4j_session,
        remote_url="https://example.com/dual-store-ingest-test.git",
    )
    ingest_cleanup.append(result.repo_id)

    assert result.status == IndexRunStatus.SUCCEEDED

    repo = inventory_session.get(Repo, result.repo_id)
    assert repo is not None
    assert repo.last_successful_index_run_id == result.index_run_id

    index_run = inventory_session.get(IndexRun, result.index_run_id)
    assert index_run is not None
    assert index_run.status == IndexRunStatus.SUCCEEDED
    assert index_run.stats == {"files": 1, "symbols": 3, "edges": 2}

    _assert_same_file_chain_inventory(
        inventory_session,
        repo_id=result.repo_id,
        index_run_id=result.index_run_id,
    )
    _assert_same_file_chain_structure(
        neo4j_session,
        inventory_session,
        repo_id=result.repo_id,
        index_run_id=result.index_run_id,
    )


def test_dual_store_ingest_reindex(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingest_cleanup: list[int],
) -> None:
    first = ingest_repo(
        REPO_KEY,
        pg_session=inventory_session,
        neo4j_session=neo4j_session,
    )
    ingest_cleanup.append(first.repo_id)

    second = ingest_repo(
        REPO_KEY,
        pg_session=inventory_session,
        neo4j_session=neo4j_session,
    )

    assert first.repo_id == second.repo_id
    assert second.index_run_id != first.index_run_id
    assert second.status == IndexRunStatus.SUCCEEDED

    repo = inventory_session.get(Repo, second.repo_id)
    assert repo is not None
    assert repo.last_successful_index_run_id == second.index_run_id

    all_calls = neo4j_session.run(
        """
        MATCH (:Symbol {repo_id: $repo_id})-[r:CALLS]->(:Symbol)
        WHERE r.repo_id = $repo_id
        RETURN r.index_run_id AS index_run_id
        ORDER BY r.index_run_id
        """,
        repo_id=second.repo_id,
    ).data()
    assert len(all_calls) == 2
    assert {row["index_run_id"] for row in all_calls} == {second.index_run_id}

    _assert_same_file_chain_structure(
        neo4j_session,
        inventory_session,
        repo_id=second.repo_id,
        index_run_id=second.index_run_id,
    )

    index_runs = inventory_session.scalars(
        select(IndexRun).where(IndexRun.repo_id == second.repo_id).order_by(IndexRun.id)
    ).all()
    assert len(index_runs) == 2
    assert index_runs[0].status == IndexRunStatus.SUCCEEDED
    assert index_runs[1].status == IndexRunStatus.SUCCEEDED
