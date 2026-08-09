"""Integration tests for Postgres-backed inventory MCP queries (P5 scope 42)."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from neo4j import Session
from sqlalchemy.orm import Session as OrmSession

from repomagic.config import load_settings
from repomagic.graph.db import create_neo4j_driver, reset_neo4j_driver_cache
from repomagic.graph.schema import apply_graph_schema
from repomagic.graph.writers import delete_repo_structure
from repomagic.ingest import ingest_repo
from repomagic.inventory.queries import (
    query_find_symbol,
    query_list_files,
    query_list_imports,
    query_list_index_runs,
    query_repo_info,
)
from repomagic.mcp.inventory_contract import (
    FindSymbolRequest,
    ListFilesRequest,
    ListImportsRequest,
    ListIndexRunsRequest,
    RepoInfoRequest,
)
from repomagic.mcp.server import (
    handle_find_symbol,
    handle_list_files,
    handle_list_imports,
    handle_list_index_runs,
    handle_repo_info,
)
from repomagic.repos.collect import repo_path
from repomagic.stages.ir import SymbolKind

CONTROL_REPO = "eval/fixtures/same-file-chain"
CROSS_PACKAGE_REPO = "eval/fixtures/cross-package-chain"
UNKNOWN_REPO = "eval/fixtures/does-not-exist"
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
def ingested_same_file_chain(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingest_cleanup: list[int],
) -> str:
    result = ingest_repo(
        CONTROL_REPO,
        pg_session=inventory_session,
        neo4j_session=neo4j_session,
    )
    ingest_cleanup.append(result.repo_id)
    inventory_session.flush()
    return str(repo_path(CONTROL_REPO).resolve())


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


def test_lookup_repo_info_after_ingest(
    inventory_session: OrmSession,
    ingested_same_file_chain: str,
) -> None:
    result = query_repo_info(
        inventory_session,
        RepoInfoRequest(repo=CONTROL_REPO),
    )

    assert result.found is True
    assert result.local_path == ingested_same_file_chain
    assert result.remote_url is None
    assert result.last_indexed_at is not None
    assert result.index_status is not None
    assert result.index_status.value == "succeeded"
    assert result.file_count == 1
    assert len(result.languages) == 1
    assert result.languages[0].language == "go"
    assert result.languages[0].file_count == 1
    assert result.summary is None


def test_list_files_root_and_miss_prefix(
    inventory_session: OrmSession,
    ingested_same_file_chain: str,
) -> None:
    chain_path = Path(ingested_same_file_chain) / "chain.go"
    expected_size = chain_path.stat().st_size

    root = query_list_files(
        inventory_session,
        ListFilesRequest(repo=CONTROL_REPO, path_prefix="", limit=50),
    )
    assert root.found is True
    assert len(root.files) == 1
    assert root.files[0].path == "chain.go"
    assert root.files[0].language == "go"
    assert root.files[0].size_bytes == expected_size

    miss = query_list_files(
        inventory_session,
        ListFilesRequest(repo=CONTROL_REPO, path_prefix="missing/", limit=50),
    )
    assert miss.found is True
    assert miss.files == []


def test_find_symbol_entry(
    inventory_session: OrmSession,
    ingested_same_file_chain: str,
) -> None:
    result = query_find_symbol(
        inventory_session,
        FindSymbolRequest(
            repo=CONTROL_REPO,
            name="Entry",
            kinds=[SymbolKind.FUNC],
            limit=10,
        ),
    )

    assert result.found is True
    assert len(result.matches) == 1
    match = result.matches[0]
    assert match.name == "Entry"
    assert match.kind == SymbolKind.FUNC
    assert match.location.file == "chain.go"
    assert match.location.start_line == 6
    assert match.location.end_line == 8
    assert match.location.symbol == "Entry"
    assert match.qualified_name is not None
    assert match.package_path is not None


def test_list_imports_cross_package_handler_prefix(
    inventory_session: OrmSession,
    ingested_cross_package_chain: str,
) -> None:
    result = query_list_imports(
        inventory_session,
        ListImportsRequest(
            repo=CROSS_PACKAGE_REPO,
            path_prefix="internal/handler/",
            limit=50,
        ),
    )

    assert result.found is True
    assert len(result.imports) == 1
    row = result.imports[0]
    assert row.file == "internal/handler/handler.go"
    assert row.imported_path == EXPECTED_HANDLER_IMPORT
    assert row.alias == "svc"
    assert row.is_dot is False
    assert row.is_blank is False
    assert row.start_line == 4
    assert row.end_line == 4


def test_list_imports_miss_prefix(
    inventory_session: OrmSession,
    ingested_cross_package_chain: str,
) -> None:
    result = query_list_imports(
        inventory_session,
        ListImportsRequest(
            repo=CROSS_PACKAGE_REPO,
            path_prefix="missing/",
            limit=50,
        ),
    )

    assert result.found is True
    assert result.imports == []


def test_list_imports_same_file_chain_empty(
    inventory_session: OrmSession,
    ingested_same_file_chain: str,
) -> None:
    result = query_list_imports(
        inventory_session,
        ListImportsRequest(repo=CONTROL_REPO, path_prefix="", limit=50),
    )

    assert result.found is True
    assert result.imports == []


def test_list_index_runs_after_ingest(
    inventory_session: OrmSession,
    ingested_cross_package_chain: str,
) -> None:
    result = query_list_index_runs(
        inventory_session,
        ListIndexRunsRequest(repo=CROSS_PACKAGE_REPO, limit=10),
    )

    assert result.found is True
    assert len(result.runs) >= 1
    current_runs = [run for run in result.runs if run.is_current]
    assert len(current_runs) == 1
    current = current_runs[0]
    assert current.status.value == "succeeded"
    assert current.started_at is not None
    assert current.finished_at is not None
    assert current.error_message is None


def test_unknown_repo_returns_not_found(inventory_session: OrmSession) -> None:
    repo_info = query_repo_info(
        inventory_session,
        RepoInfoRequest(repo=UNKNOWN_REPO),
    )
    list_files = query_list_files(
        inventory_session,
        ListFilesRequest(repo=UNKNOWN_REPO, path_prefix="", limit=10),
    )
    find_symbol = query_find_symbol(
        inventory_session,
        FindSymbolRequest(repo=UNKNOWN_REPO, name="Entry", limit=10),
    )
    list_imports = query_list_imports(
        inventory_session,
        ListImportsRequest(repo=UNKNOWN_REPO, path_prefix="", limit=10),
    )
    list_index_runs = query_list_index_runs(
        inventory_session,
        ListIndexRunsRequest(repo=UNKNOWN_REPO, limit=10),
    )

    assert repo_info.found is False
    assert list_files.found is False
    assert find_symbol.found is False
    assert list_imports.found is False
    assert list_index_runs.found is False


def test_handlers_use_injected_session(
    inventory_session: OrmSession,
    ingested_same_file_chain: str,
) -> None:
    repo_payload = handle_repo_info(
        repo=CONTROL_REPO,
        _pg_session=inventory_session,
    )
    assert repo_payload["found"] is True
    assert repo_payload["local_path"] == ingested_same_file_chain
    assert repo_payload["file_count"] == 1

    files_payload = handle_list_files(
        repo=CONTROL_REPO,
        path_prefix="",
        limit=50,
        _pg_session=inventory_session,
    )
    assert files_payload["found"] is True
    assert files_payload["files"][0]["path"] == "chain.go"

    symbol_payload = handle_find_symbol(
        repo=CONTROL_REPO,
        name="Entry",
        kinds=["func"],
        limit=10,
        _pg_session=inventory_session,
    )
    assert symbol_payload["found"] is True
    assert symbol_payload["matches"][0]["name"] == "Entry"
    assert symbol_payload["matches"][0]["location"]["start_line"] == 6

    unknown_payload = handle_repo_info(
        repo=UNKNOWN_REPO,
        _pg_session=inventory_session,
    )
    assert unknown_payload["found"] is False


def test_p13_handlers_use_injected_session(
    inventory_session: OrmSession,
    ingested_cross_package_chain: str,
) -> None:
    imports_payload = handle_list_imports(
        repo=CROSS_PACKAGE_REPO,
        path_prefix="internal/handler/",
        limit=50,
        _pg_session=inventory_session,
    )
    assert imports_payload["found"] is True
    assert imports_payload["imports"][0]["file"] == "internal/handler/handler.go"
    assert imports_payload["imports"][0]["imported_path"] == EXPECTED_HANDLER_IMPORT

    runs_payload = handle_list_index_runs(
        repo=CROSS_PACKAGE_REPO,
        limit=10,
        _pg_session=inventory_session,
    )
    assert runs_payload["found"] is True
    assert any(run["is_current"] for run in runs_payload["runs"])
