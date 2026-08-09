from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from neo4j import Session
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from repomagic.config import load_settings
from repomagic.graph.db import create_neo4j_driver, reset_neo4j_driver_cache
from repomagic.graph.ids import make_imports_edge_id
from repomagic.graph.schema import apply_graph_schema
from repomagic.graph.writers import delete_repo_structure, write_structure_run
from repomagic.inventory.models import IndexRun, IndexRunStatus, Repo
from repomagic.provenance.models import Evidence
from repomagic.stages import run_go_pipeline, run_same_file_pipeline
from repomagic.stages.ir import ExtractBundle, ResolveResult

CONTROL_FILE = "eval/fixtures/same-file-chain/chain.go"
REPO_KEY = "eval/fixtures/same-file-chain"

CROSS_PACKAGE_ROOT = Path("eval/fixtures/cross-package-chain")
CROSS_PACKAGE_REPO = "eval/fixtures/cross-package-chain"
CROSS_PACKAGE_FILES = [
    "internal/handler/handler.go",
    "internal/svc/service.go",
    "internal/repo/repo.go",
    "internal/db/queries.go",
]
CROSS_PACKAGE_SVC = (
    "github.com/repomagic/eval/fixtures/cross-package-chain/internal/svc"
)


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
def graph_repo(
    provenance_session: OrmSession,
    neo4j_session: Session,
) -> Generator[tuple[int, int], None, None]:
    repo = Repo(
        local_path="/tmp/graph-writer-test-repo",
        remote_url="https://example.com/graph-writer-test.git",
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

    yield repo.id, index_run.id

    delete_repo_structure(neo4j_session, repo.id)


@pytest.fixture
def same_file_chain() -> tuple[object, ExtractBundle, ResolveResult]:
    source = Path(CONTROL_FILE).read_bytes()
    return run_same_file_pipeline(REPO_KEY, [(CONTROL_FILE, source)])


@pytest.fixture
def cross_package_chain() -> tuple[object, ExtractBundle, ResolveResult]:
    sources = [
        (path, (CROSS_PACKAGE_ROOT / path).read_bytes()) for path in CROSS_PACKAGE_FILES
    ]
    return run_go_pipeline(CROSS_PACKAGE_REPO, sources)


def test_make_imports_edge_id() -> None:
    assert make_imports_edge_id(7, 42, "imp:handler.go:4:svc") == (
        "imports:7:42:imp:handler.go:4:svc"
    )

def test_graph_schema_applies_idempotently(neo4j_session: Session) -> None:
    apply_graph_schema(neo4j_session)
    apply_graph_schema(neo4j_session)


def test_structure_writers_same_file_chain(
    neo4j_session: Session,
    provenance_session: OrmSession,
    graph_repo: tuple[int, int],
    same_file_chain: tuple[object, ExtractBundle, ResolveResult],
) -> None:
    repo_id, index_run_id = graph_repo
    _, bundle, result = same_file_chain

    write_structure_run(
        neo4j_session,
        provenance_session,
        repo_id=repo_id,
        index_run_id=index_run_id,
        symbols=bundle.symbols,
        entry_candidates=bundle.entry_candidates,
        sink_candidates=bundle.sink_candidates,
        resolve_result=result,
    )
    provenance_session.flush()

    symbol_rows = neo4j_session.run(
        """
        MATCH (s:Symbol {repo_id: $repo_id})
        RETURN s.symbol_id AS symbol_id, s.is_entry AS is_entry, s.is_sink AS is_sink
        ORDER BY s.symbol_id
        """,
        repo_id=repo_id,
    ).data()
    assert len(symbol_rows) == 3
    assert any(row["symbol_id"] == "sym:samefilechain.Entry" and row["is_entry"] for row in symbol_rows)
    assert any(
        row["symbol_id"] == "sym:samefilechain.SinkDB" and row["is_sink"] for row in symbol_rows
    )

    call_rows = neo4j_session.run(
        """
        MATCH (from:Symbol {repo_id: $repo_id})-[r:CALLS]->(to:Symbol)
        WHERE r.repo_id = $repo_id AND r.index_run_id = $index_run_id
        RETURN from.symbol_id AS from_symbol_id,
               to.symbol_id AS to_symbol_id,
               r.confidence AS confidence,
               r.method AS method,
               r.evidence_id AS evidence_id
        ORDER BY r.call_site_id
        """,
        repo_id=repo_id,
        index_run_id=index_run_id,
    ).data()
    assert len(call_rows) == 2
    by_from = {row["from_symbol_id"]: row for row in call_rows}
    entry_edge = by_from["sym:samefilechain.Entry"]
    mid_edge = by_from["sym:samefilechain.Mid"]
    assert entry_edge["to_symbol_id"] == "sym:samefilechain.Mid"
    assert entry_edge["confidence"] == "confident"
    assert entry_edge["method"] == "same_file_ast"
    assert mid_edge["to_symbol_id"] == "sym:samefilechain.SinkDB"

    evidence_rows = provenance_session.scalars(
        select(Evidence).where(
            Evidence.repo_id == repo_id,
            Evidence.index_run_id == index_run_id,
        )
    ).all()
    assert len(evidence_rows) == 2
    evidence_ids = {str(row.id) for row in evidence_rows}
    assert {row["evidence_id"] for row in call_rows} == evidence_ids

    callees = neo4j_session.run(
        """
        MATCH (caller:Symbol {repo_id: $repo_id, symbol_id: $from_symbol_id})
              -[r:CALLS]->(callee:Symbol)
        WHERE r.repo_id = $repo_id
          AND r.index_run_id = $index_run_id
          AND r.confidence = 'confident'
        RETURN callee.symbol_id AS symbol_id
        """,
        repo_id=repo_id,
        index_run_id=index_run_id,
        from_symbol_id="sym:samefilechain.Entry",
    ).data()
    assert callees == [{"symbol_id": "sym:samefilechain.Mid"}]


def test_structure_writers_cross_package_imports(
    neo4j_session: Session,
    provenance_session: OrmSession,
    graph_repo: tuple[int, int],
    cross_package_chain: tuple[object, ExtractBundle, ResolveResult],
) -> None:
    repo_id, index_run_id = graph_repo
    _, bundle, result = cross_package_chain

    write_structure_run(
        neo4j_session,
        provenance_session,
        repo_id=repo_id,
        index_run_id=index_run_id,
        symbols=bundle.symbols,
        entry_candidates=bundle.entry_candidates,
        sink_candidates=bundle.sink_candidates,
        resolve_result=result,
        imports=bundle.imports,
        file_languages={"internal/handler/handler.go": "go"},
    )
    provenance_session.flush()

    handler_import = next(
        imp for imp in bundle.imports if imp.file == "internal/handler/handler.go"
    )
    expected_edge_id = make_imports_edge_id(repo_id, index_run_id, handler_import.id)

    import_rows = neo4j_session.run(
        """
        MATCH (f:File {repo_id: $repo_id, path: 'internal/handler/handler.go'})
              -[r:IMPORTS]->(p:Package)
        WHERE r.repo_id = $repo_id AND r.index_run_id = $index_run_id
        RETURN f.path AS file_path,
               f.language AS language,
               p.module_path AS module_path,
               r.edge_id AS edge_id,
               r.import_id AS import_id,
               r.alias AS alias,
               r.is_dot AS is_dot,
               r.is_blank AS is_blank,
               r.confidence AS confidence,
               r.method AS method
        """,
        repo_id=repo_id,
        index_run_id=index_run_id,
    ).data()
    assert len(import_rows) == 1
    row = import_rows[0]
    assert row["file_path"] == "internal/handler/handler.go"
    assert row["language"] == "go"
    assert row["module_path"] == CROSS_PACKAGE_SVC
    assert row["edge_id"] == expected_edge_id
    assert row["import_id"] == handler_import.id
    assert row["alias"] == handler_import.alias
    assert row["is_dot"] is False
    assert row["is_blank"] is False
    assert row["confidence"] == "confident"
    assert row["method"] == "extract_decl"

    counts = neo4j_session.run(
        """
        MATCH (f:File {repo_id: $repo_id})
        WITH count(f) AS files
        MATCH (p:Package {repo_id: $repo_id})
        WITH files, count(p) AS packages
        MATCH ()-[r:IMPORTS {repo_id: $repo_id, index_run_id: $index_run_id}]->()
        RETURN files, packages, count(r) AS imports
        """,
        repo_id=repo_id,
        index_run_id=index_run_id,
    ).single()
    assert counts is not None
    assert counts["files"] == 3
    assert counts["packages"] == 3
    assert counts["imports"] == 3

    delete_repo_structure(neo4j_session, repo_id)

    remaining = neo4j_session.run(
        """
        MATCH (n {repo_id: $repo_id})
        RETURN labels(n) AS labels, count(*) AS count
        """,
        repo_id=repo_id,
    ).data()
    import_labels = {
        label
        for row in remaining
        for label in row["labels"]
        if label in {"File", "Package"}
    }
    assert import_labels == set()

    import_rels = neo4j_session.run(
        """
        MATCH ()-[r:IMPORTS {repo_id: $repo_id}]->()
        RETURN count(r) AS count
        """,
        repo_id=repo_id,
    ).single()
    assert import_rels is not None
    assert import_rels["count"] == 0
