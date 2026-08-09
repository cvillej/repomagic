"""Integration tests for Neo4j-backed structure MCP queries (P5 scope 45)."""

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
from repomagic.mcp.contract import (
    CalleesRequest,
    CallersRequest,
    PathRequest,
    SymbolRef,
)
from repomagic.mcp.server import handle_callees, handle_callers, handle_path
from repomagic.query.context import RepoContextError, resolve_query_context
from repomagic.query.store import query_callees_store, query_callers_store, query_path_store
from repomagic.repos.collect import repo_path
from repomagic.stages.ir import Confidence, Location, ResolutionMethod, SinkKind

CONTROL_REPO = "eval/fixtures/same-file-chain"
R2_REPO = "eval/fixtures/r2-slice"
CHI_REPO = "eval/fixtures/chi-sqlx-slice"
R1_REPO = "eval/fixtures/r1-fastapi-slice"
R4_REPO = "eval/fixtures/r4-spring-slice"
R5_REPO = "eval/fixtures/r5-express-slice"
R6_REPO = "eval/fixtures/r6-express-slice"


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
def ingested_r2_slice(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingest_cleanup: list[int],
) -> str:
    result = ingest_repo(
        R2_REPO,
        pg_session=inventory_session,
        neo4j_session=neo4j_session,
    )
    ingest_cleanup.append(result.repo_id)
    inventory_session.flush()
    return str(repo_path(R2_REPO).resolve())


@pytest.fixture
def ingested_chi_sqlx_slice(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingest_cleanup: list[int],
) -> str:
    result = ingest_repo(
        CHI_REPO,
        pg_session=inventory_session,
        neo4j_session=neo4j_session,
    )
    ingest_cleanup.append(result.repo_id)
    inventory_session.flush()
    return str(repo_path(CHI_REPO).resolve())


@pytest.fixture
def ingested_r1_fastapi_slice(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingest_cleanup: list[int],
) -> str:
    result = ingest_repo(
        R1_REPO,
        pg_session=inventory_session,
        neo4j_session=neo4j_session,
    )
    ingest_cleanup.append(result.repo_id)
    inventory_session.flush()
    return str(repo_path(R1_REPO).resolve())


@pytest.fixture
def ingested_r4_spring_slice(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingest_cleanup: list[int],
) -> str:
    result = ingest_repo(
        R4_REPO,
        pg_session=inventory_session,
        neo4j_session=neo4j_session,
    )
    ingest_cleanup.append(result.repo_id)
    inventory_session.flush()
    return str(repo_path(R4_REPO).resolve())


@pytest.fixture
def ingested_r5_express_slice(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingest_cleanup: list[int],
) -> str:
    result = ingest_repo(
        R5_REPO,
        pg_session=inventory_session,
        neo4j_session=neo4j_session,
    )
    ingest_cleanup.append(result.repo_id)
    inventory_session.flush()
    return str(repo_path(R5_REPO).resolve())


@pytest.fixture
def ingested_r6_express_slice(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingest_cleanup: list[int],
) -> str:
    result = ingest_repo(
        R6_REPO,
        pg_session=inventory_session,
        neo4j_session=neo4j_session,
    )
    ingest_cleanup.append(result.repo_id)
    inventory_session.flush()
    return str(repo_path(R6_REPO).resolve())


def test_resolve_query_context_uses_indexed_local_path(
    inventory_session: OrmSession,
    ingested_same_file_chain: str,
) -> None:
    context = resolve_query_context(inventory_session, CONTROL_REPO)
    assert context.local_path == ingested_same_file_chain
    assert context.index_run_id > 0


def test_store_path_hit_clean(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingested_same_file_chain: str,
) -> None:
    request = PathRequest(
        repo=CONTROL_REPO,
        entry=SymbolRef(
            location=Location(file="chain.go", start_line=6, symbol="Entry"),
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=8,
        max_paths=5,
    )
    result = query_path_store(neo4j_session, inventory_session, request)

    assert len(result.paths) == 1
    path = result.paths[0]
    assert len(path.hops) == 2
    assert path.hops[0].from_.symbol == "Entry"
    assert path.hops[0].to.symbol == "Mid"
    assert path.hops[0].confidence == Confidence.CONFIDENT
    assert path.hops[0].method == ResolutionMethod.SAME_FILE_AST
    assert path.hops[1].from_.symbol == "Mid"
    assert path.hops[1].to.symbol == "SinkDB"
    assert path.sink is not None
    assert path.sink.kind == SinkKind.DB
    assert path.sink.location.symbol == "SinkDB"
    assert result.unresolved == []


def test_store_callers_and_callees(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingested_same_file_chain: str,
) -> None:
    mid_ref = SymbolRef(
        location=Location(file="chain.go", start_line=11, symbol="Mid"),
    )

    callers = query_callers_store(
        neo4j_session,
        inventory_session,
        CallersRequest(repo=CONTROL_REPO, symbol=mid_ref, min_confidence=Confidence.CONFIDENT, limit=10),
    )
    assert len(callers.edges) == 1
    assert callers.edges[0].from_.symbol == "Entry"
    assert callers.edges[0].to.symbol == "Mid"

    callees = query_callees_store(
        neo4j_session,
        inventory_session,
        CalleesRequest(repo=CONTROL_REPO, symbol=mid_ref, min_confidence=Confidence.CONFIDENT, limit=10),
    )
    assert len(callees.edges) == 1
    assert callees.edges[0].from_.symbol == "Mid"
    assert callees.edges[0].to.symbol == "SinkDB"


def test_store_confident_only_path(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingested_same_file_chain: str,
) -> None:
    request = PathRequest(
        repo=CONTROL_REPO,
        entry=SymbolRef(
            location=Location(file="chain.go", start_line=6, symbol="Entry"),
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=4,
        max_paths=5,
    )
    result = query_path_store(neo4j_session, inventory_session, request)
    assert len(result.paths) == 1
    assert all(hop.confidence == Confidence.CONFIDENT for hop in result.paths[0].hops)


def test_handlers_use_store_sessions(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingested_same_file_chain: str,
) -> None:
    payload = handle_path(
        repo=CONTROL_REPO,
        entry={"location": {"file": "chain.go", "start_line": 6, "symbol": "Entry"}},
        toward=["db"],
        include_hypotheses=False,
        max_hops=8,
        max_paths=5,
        _neo4j_session=neo4j_session,
        _pg_session=inventory_session,
    )
    assert len(payload["paths"]) == 1
    assert payload["paths"][0]["hops"][0]["from"]["symbol"] == "Entry"
    assert payload.get("error") is None

    symbol = {"location": {"file": "chain.go", "start_line": 11, "symbol": "Mid"}}
    callers_payload = handle_callers(
        repo=CONTROL_REPO,
        symbol=symbol,
        min_confidence="confident",
        limit=10,
        _neo4j_session=neo4j_session,
        _pg_session=inventory_session,
    )
    assert len(callers_payload["edges"]) == 1

    callees_payload = handle_callees(
        repo=CONTROL_REPO,
        symbol=symbol,
        min_confidence="confident",
        limit=10,
        _neo4j_session=neo4j_session,
        _pg_session=inventory_session,
    )
    assert len(callees_payload["edges"]) == 1


def test_unindexed_repo_returns_error(inventory_session: OrmSession) -> None:
    with pytest.raises(FileNotFoundError, match="Repo not indexed"):
        resolve_query_context(inventory_session, "eval/fixtures/does-not-exist")


def test_repo_without_successful_run_raises(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingest_cleanup: list[int],
) -> None:
    from repomagic.inventory.models import Repo
    from repomagic.inventory.writers import upsert_repo

    repo = upsert_repo(
        inventory_session,
        local_path=str(repo_path(CONTROL_REPO).resolve()),
    )
    ingest_cleanup.append(repo.id)
    inventory_session.flush()

    with pytest.raises(RepoContextError, match="no successful index run"):
        resolve_query_context(inventory_session, CONTROL_REPO)


def test_store_r2_wired_create_path_hit_clean(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingested_r2_slice: str,
) -> None:
    request = PathRequest(
        repo=R2_REPO,
        entry=SymbolRef(
            qualified_name="rest.TaskHandler.CreateTask",
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path_store(neo4j_session, inventory_session, request)

    assert result.paths
    best_path = max(result.paths, key=lambda path: len(path.hops))
    assert len(best_path.hops) >= 3
    hop_targets = [hop.to.symbol for hop in best_path.hops]
    assert "Create" in (hop_targets[0] or "")
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.DB
    assert best_path.sink.location.symbol is not None
    assert "InsertTask" in best_path.sink.location.symbol

    for path in result.paths:
        for hop in path.hops:
            assert hop.confidence == Confidence.CONFIDENT
            assert hop.method != ResolutionMethod.NAME_HEURISTIC
            if hop.to.symbol is not None:
                assert "elasticsearch" not in hop.to.symbol.lower()
                assert "kafka" not in hop.to.symbol.lower()

    interface_unresolved = [
        item
        for item in result.unresolved
        if "TaskService" in (item.note or "") or "TaskRepository" in (item.note or "")
    ]
    assert interface_unresolved == []


def test_store_r2_wired_delete_path_hit_clean(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingested_r2_slice: str,
) -> None:
    request = PathRequest(
        repo=R2_REPO,
        entry=SymbolRef(
            qualified_name="rest.TaskHandler.DeleteTask",
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path_store(neo4j_session, inventory_session, request)

    assert result.paths
    best_path = max(result.paths, key=lambda path: len(path.hops))
    assert len(best_path.hops) >= 3
    hop_targets = [hop.to.symbol for hop in best_path.hops]
    assert "Delete" in (hop_targets[0] or "")
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.DB
    assert best_path.sink.location.symbol is not None
    assert "DeleteTask" in best_path.sink.location.symbol

    for path in result.paths:
        for hop in path.hops:
            assert hop.confidence == Confidence.CONFIDENT
            assert hop.method != ResolutionMethod.NAME_HEURISTIC
            if hop.to.symbol is not None:
                assert "elasticsearch" not in hop.to.symbol.lower()
                assert "kafka" not in hop.to.symbol.lower()
                assert "InsertTask" not in hop.to.symbol
                assert "Create" not in hop.to.symbol
        if path.sink is not None and path.sink.location.symbol is not None:
            assert "InsertTask" not in path.sink.location.symbol
            assert "Create" not in path.sink.location.symbol

    interface_unresolved = [
        item
        for item in result.unresolved
        if "TaskService" in (item.note or "") or "TaskRepository" in (item.note or "")
    ]
    assert interface_unresolved == []


def test_store_chi_create_path_hit_clean(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingested_chi_sqlx_slice: str,
) -> None:
    request = PathRequest(
        repo=CHI_REPO,
        entry=SymbolRef(
            qualified_name="handler.Handler.Create",
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path_store(neo4j_session, inventory_session, request)

    assert result.paths
    best_path = max(result.paths, key=lambda path: len(path.hops))
    assert len(best_path.hops) == 3
    hop_targets = [hop.to.symbol for hop in best_path.hops]
    assert "Create" in (hop_targets[0] or "")
    assert "Create" in (hop_targets[1] or "")
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.DB
    assert best_path.sink.location.symbol is not None
    assert "InsertBook" in best_path.sink.location.symbol

    for path in result.paths:
        for hop in path.hops:
            assert hop.confidence == Confidence.CONFIDENT
            assert hop.method != ResolutionMethod.NAME_HEURISTIC
            if hop.to.symbol is not None:
                assert "entBookCreate" not in hop.to.symbol

    interface_unresolved = [
        item
        for item in result.unresolved
        if "BookCreator" in (item.note or "")
        or "BookWriter" in (item.note or "")
        or "BookUseCase" in (item.note or "")
        or "BookRepository" in (item.note or "")
    ]
    assert interface_unresolved == []


def test_store_chi_get_path_hit_clean(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingested_chi_sqlx_slice: str,
) -> None:
    request = PathRequest(
        repo=CHI_REPO,
        entry=SymbolRef(
            qualified_name="handler.Handler.Get",
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path_store(neo4j_session, inventory_session, request)

    assert result.paths
    best_path = max(result.paths, key=lambda path: len(path.hops))
    assert len(best_path.hops) == 3
    hop_targets = [hop.to.symbol for hop in best_path.hops]
    assert "Read" in (hop_targets[0] or "")
    assert "Read" in (hop_targets[1] or "")
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.DB
    assert best_path.sink.location.symbol is not None
    assert "SelectBookByID" in best_path.sink.location.symbol

    for path in result.paths:
        for hop in path.hops:
            assert hop.confidence == Confidence.CONFIDENT
            assert hop.method != ResolutionMethod.NAME_HEURISTIC
            if hop.to.symbol is not None:
                assert "InsertBook" not in hop.to.symbol
                assert "entBookCreate" not in hop.to.symbol
        if path.sink is not None and path.sink.location.symbol is not None:
            assert "InsertBook" not in path.sink.location.symbol
            assert "entBookCreate" not in path.sink.location.symbol

    interface_unresolved = [
        item
        for item in result.unresolved
        if "BookCreator" in (item.note or "")
        or "BookWriter" in (item.note or "")
        or "BookReader" in (item.note or "")
        or "BookUseCase" in (item.note or "")
        or "BookRepository" in (item.note or "")
    ]
    assert interface_unresolved == []


def test_store_r2_config_path_hit_clean(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingested_r2_slice: str,
) -> None:
    request = PathRequest(
        repo=R2_REPO,
        entry=SymbolRef(qualified_name="main.run"),
        toward=["config"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path_store(neo4j_session, inventory_session, request)

    assert result.paths
    best_path = max(result.paths, key=lambda path: len(path.hops))
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.CONFIG


def test_store_r2_config_db_open_path_hit_clean(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingested_r2_slice: str,
) -> None:
    request = PathRequest(
        repo=R2_REPO,
        entry=SymbolRef(qualified_name="main.run"),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path_store(neo4j_session, inventory_session, request)

    assert result.paths
    best_path = max(result.paths, key=lambda path: len(path.hops))
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.DB


def test_store_r1_config_path_hit_clean(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingested_r1_fastapi_slice: str,
) -> None:
    request = PathRequest(
        repo=R1_REPO,
        entry=SymbolRef(qualified_name="app.api.routes.login.login_access_token"),
        toward=["config"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path_store(neo4j_session, inventory_session, request)

    assert result.paths
    path = result.paths[0]
    assert path.sink is not None
    assert path.sink.kind == SinkKind.CONFIG


def test_store_r4_create_path_hit_clean(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingested_r4_spring_slice: str,
) -> None:
    request = PathRequest(
        repo=R4_REPO,
        entry=SymbolRef(
            qualified_name=(
                "io.github.raeperd.realworld.application.article."
                "ArticleRestController.postArticle"
            ),
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path_store(neo4j_session, inventory_session, request)

    assert result.paths
    best_path = max(result.paths, key=lambda path: len(path.hops))
    assert len(best_path.hops) >= 2
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.DB
    assert best_path.sink.location.symbol is not None
    assert "save" in best_path.sink.location.symbol

    for path in result.paths:
        for hop in path.hops:
            assert hop.confidence == Confidence.CONFIDENT
            assert hop.method != ResolutionMethod.NAME_HEURISTIC

    interface_unresolved = [
        item
        for item in result.unresolved
        if "ArticleService" in (item.note or "") or "ArticleRepository" in (item.note or "")
    ]
    assert interface_unresolved == []


def test_store_r4_login_path_hit_clean(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingested_r4_spring_slice: str,
) -> None:
    request = PathRequest(
        repo=R4_REPO,
        entry=SymbolRef(
            qualified_name=(
                "io.github.raeperd.realworld.application.user.UserRestController.loginUser"
            ),
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path_store(neo4j_session, inventory_session, request)

    assert result.paths
    best_path = max(result.paths, key=lambda path: len(path.hops))
    assert len(best_path.hops) >= 2
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.DB
    assert best_path.sink.location.symbol is not None
    assert "findFirstByEmail" in best_path.sink.location.symbol

    for path in result.paths:
        for hop in path.hops:
            assert hop.confidence == Confidence.CONFIDENT
            assert hop.method != ResolutionMethod.NAME_HEURISTIC

    interface_unresolved = [
        item
        for item in result.unresolved
        if "UserService" in (item.note or "") or "UserRepository" in (item.note or "")
    ]
    assert interface_unresolved == []


def test_store_r5_create_path_hit_clean(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingested_r5_express_slice: str,
) -> None:
    request = PathRequest(
        repo=R5_REPO,
        entry=SymbolRef(
            location=Location(
                file="src/app/routes/article/article.controller.ts",
                start_line=6,
                symbol="postArticleHandler",
            ),
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path_store(neo4j_session, inventory_session, request)

    assert result.paths
    best_path = max(result.paths, key=lambda path: len(path.hops))
    assert len(best_path.hops) >= 1
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.DB

    for path in result.paths:
        for hop in path.hops:
            assert hop.confidence == Confidence.CONFIDENT
            assert hop.method != ResolutionMethod.NAME_HEURISTIC


def test_store_r6_create_path_hit_clean(
    inventory_session: OrmSession,
    neo4j_session: Session,
    ingested_r6_express_slice: str,
) -> None:
    request = PathRequest(
        repo=R6_REPO,
        entry=SymbolRef(
            location=Location(
                file="routes/api/articles.js",
                start_line=6,
                symbol="postArticleHandler",
            ),
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path_store(neo4j_session, inventory_session, request)

    assert result.paths
    assert result.paths[0].sink is not None
    assert result.paths[0].sink.kind == SinkKind.DB
