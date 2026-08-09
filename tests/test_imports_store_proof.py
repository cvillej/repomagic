"""Integration proof for Neo4j :IMPORTS query store (P21 scope 977)."""

from __future__ import annotations

from collections.abc import Generator

import pytest
from neo4j import Session
from sqlalchemy.orm import Session as OrmSession

from repomagic.config import load_settings
from repomagic.graph.db import create_neo4j_driver, reset_neo4j_driver_cache
from repomagic.graph.schema import apply_graph_schema
from repomagic.graph.writers import delete_repo_structure
from repomagic.ingest import ingest_repo
from repomagic.inventory.queries import query_list_imports
from repomagic.mcp.inventory_contract import ListImportsRequest
from repomagic.query.store import ImportsStoreRequest, query_imports_store
from repomagic.repos.collect import repo_path

CROSS_PACKAGE_REPO = "eval/fixtures/cross-package-chain"
HANDLER_FILE = "internal/handler/handler.go"
EXPECTED_HANDLER_IMPORT = (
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
def ingest_cleanup(neo4j_session: Session) -> Generator[list[int], None, None]:
    repo_ids: list[int] = []
    yield repo_ids
    for repo_id in repo_ids:
        delete_repo_structure(neo4j_session, repo_id)


@pytest.fixture
def ingested_cross_package_chain(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingest_cleanup: list[int],
) -> str:
    result = ingest_repo(
        CROSS_PACKAGE_REPO,
        pg_session=inventory_session,
        neo4j_session=neo4j_session,
    )
    ingest_cleanup.append(result.repo_id)
    inventory_session.flush()
    return str(repo_path(CROSS_PACKAGE_REPO).resolve())


def test_imports_store_cross_package_handler_file(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingested_cross_package_chain: str,
) -> None:
    graph_result = query_imports_store(
        neo4j_session,
        inventory_session,
        ImportsStoreRequest(
            repo=CROSS_PACKAGE_REPO,
            file_path=HANDLER_FILE,
        ),
    )

    assert graph_result.found is True
    assert len(graph_result.imports) == 1
    row = graph_result.imports[0]
    assert row.file == HANDLER_FILE
    assert row.module_path == EXPECTED_HANDLER_IMPORT
    assert row.alias == "svc"
    assert row.is_dot is False
    assert row.is_blank is False
    assert row.confidence == "confident"
    assert row.method == "extract_decl"
    assert row.import_id.startswith("imp:")
    assert row.edge_id.startswith("imports:")


def test_imports_store_matches_postgres_list_imports(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingested_cross_package_chain: str,
) -> None:
    graph_result = query_imports_store(
        neo4j_session,
        inventory_session,
        ImportsStoreRequest(
            repo=CROSS_PACKAGE_REPO,
            path_prefix="internal/handler/",
            limit=50,
        ),
    )
    postgres_result = query_list_imports(
        inventory_session,
        ListImportsRequest(
            repo=CROSS_PACKAGE_REPO,
            path_prefix="internal/handler/",
            limit=50,
        ),
    )

    assert graph_result.found is True
    assert postgres_result.found is True
    assert len(graph_result.imports) == len(postgres_result.imports) == 1

    graph_row = graph_result.imports[0]
    postgres_row = postgres_result.imports[0]

    assert graph_row.file == postgres_row.file == HANDLER_FILE
    assert graph_row.module_path == postgres_row.imported_path == EXPECTED_HANDLER_IMPORT
    assert graph_row.alias == postgres_row.alias == "svc"
    assert graph_row.is_dot == postgres_row.is_dot is False
    assert graph_row.is_blank == postgres_row.is_blank is False


def test_imports_store_unknown_repo(
    inventory_session: OrmSession,
    neo4j_session: Session,
) -> None:
    result = query_imports_store(
        neo4j_session,
        inventory_session,
        ImportsStoreRequest(repo="eval/fixtures/does-not-exist"),
    )

    assert result.found is False
    assert result.imports == ()
