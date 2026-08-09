"""R1 FastAPI pin slice — entry, sink labels, and path (P4)."""

from __future__ import annotations

from pathlib import Path

import pytest

from repomagic.mcp.contract import CalleesRequest, PathRequest, SymbolRef
from repomagic.query import GraphIndex, load_graph_index, query_callees, query_path
from repomagic.stages import Confidence, run_python_pipeline
from repomagic.stages.ir import EntryKind, Location, ResolutionMethod, SinkKind

FIXTURE_ROOT = Path("eval/fixtures/r1-fastapi-slice")
REPO_KEY = "eval/fixtures/r1-fastapi-slice"

R1_FILES = [
    "backend/app/api/deps.py",
    "backend/app/api/routes/login.py",
    "backend/app/api/routes/items.py",
    "backend/app/crud.py",
    "backend/app/core/security.py",
    "backend/app/core/config.py",
    "backend/app/core/db.py",
]


@pytest.fixture
def r1_sources() -> list[tuple[str, bytes]]:
    return [(path, (FIXTURE_ROOT / path).read_bytes()) for path in R1_FILES]


@pytest.fixture
def r1_index(r1_sources: list[tuple[str, bytes]]) -> GraphIndex:
    return load_graph_index(REPO_KEY, py_files=r1_sources)


def test_r1_login_route_entry(r1_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_python_pipeline(REPO_KEY, r1_sources)

    login_entries = [
        entry
        for entry in bundle.entry_candidates
        if entry.symbol_id == "sym:app.api.routes.login.login_access_token"
    ]
    assert len(login_entries) == 1
    entry = login_entries[0]
    assert entry.kind == EntryKind.HTTP_HANDLER
    assert entry.heuristic == "fastapi_api_route_decorator"
    assert entry.discovery_confidence == Confidence.CONFIDENT


def test_r1_create_item_route_entry(r1_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_python_pipeline(REPO_KEY, r1_sources)

    create_entries = [
        entry
        for entry in bundle.entry_candidates
        if entry.symbol_id == "sym:app.api.routes.items.create_item"
    ]
    assert len(create_entries) == 1
    assert create_entries[0].discovery_confidence == Confidence.CONFIDENT


def test_r1_session_write_sinks_on_create_item(r1_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_python_pipeline(REPO_KEY, r1_sources)

    create_handler = "sym:app.api.routes.items.create_item"
    write_sinks = [
        sink
        for sink in bundle.sink_candidates
        if sink.symbol_id == create_handler
        and sink.heuristic == "sqlmodel_session_write"
        and sink.discovery_confidence == Confidence.CONFIDENT
    ]
    methods = {sink.operation_hint for sink in write_sinks}
    assert "ADD" in methods
    assert "COMMIT" in methods


def test_r1_crud_create_item_is_hypothesis_only(r1_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_python_pipeline(REPO_KEY, r1_sources)

    crud_create = [
        sink
        for sink in bundle.sink_candidates
        if sink.symbol_id == "sym:app.crud.create_item"
        and sink.heuristic == "repository_method_name"
    ]
    assert len(crud_create) == 1
    assert crud_create[0].discovery_confidence == Confidence.HYPOTHESIS


def test_r1_no_confident_edge_to_unused_crud_create_item(r1_index: GraphIndex) -> None:
    create_handler = "sym:app.api.routes.items.create_item"
    crud_create = "sym:app.crud.create_item"

    confident_to_crud = [
        edge
        for edge in r1_index.outgoing.get(create_handler, [])
        if edge.to_symbol_id == crud_create and edge.confidence == Confidence.CONFIDENT
    ]
    assert confident_to_crud == []


def test_r1_login_path_reaches_authenticate_and_security(r1_index: GraphIndex) -> None:
    request = PathRequest(
        repo=REPO_KEY,
        entry=SymbolRef(
            location=Location(
                file="backend/app/api/routes/login.py",
                start_line=16,
                symbol="login_access_token",
            ),
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=8,
        max_paths=5,
    )
    result = query_path(r1_index, request)

    assert len(result.paths) >= 1
    path = result.paths[0]
    symbols = {hop.to.symbol for hop in path.hops if hop.to.symbol}
    assert "authenticate" in symbols
    assert path.sink is not None
    assert path.sink.kind == SinkKind.DB

    callees = query_callees(
        r1_index,
        CalleesRequest(
            repo=REPO_KEY,
            symbol=SymbolRef(
                location=Location(
                    file="backend/app/api/routes/login.py",
                    start_line=16,
                    symbol="login_access_token",
                ),
            ),
            min_confidence=Confidence.CONFIDENT,
            limit=10,
        ),
    )
    callee_symbols = {edge.to.symbol for edge in callees.edges}
    assert "create_access_token" in callee_symbols


def test_r1_create_item_path_has_session_writes(r1_index: GraphIndex) -> None:
    request = PathRequest(
        repo=REPO_KEY,
        entry=SymbolRef(
            location=Location(
                file="backend/app/api/routes/items.py",
                start_line=20,
                symbol="create_item",
            ),
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=8,
        max_paths=5,
    )
    result = query_path(r1_index, request)

    assert len(result.paths) >= 1
    path = result.paths[0]
    assert path.sink is not None
    assert path.sink.kind == SinkKind.DB

    create_handler = "sym:app.api.routes.items.create_item"
    dep_edges = [
        edge
        for edge in r1_index.outgoing.get(create_handler, [])
        if edge.to_symbol_id == "sym:app.api.deps.get_current_user"
        and edge.confidence == Confidence.CONFIDENT
    ]
    assert len(dep_edges) == 1


def test_r1_authenticate_has_session_exec_sink(r1_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_python_pipeline(REPO_KEY, r1_sources)

    exec_sinks = [
        sink
        for sink in bundle.sink_candidates
        if sink.symbol_id == "sym:app.crud.authenticate"
        and sink.heuristic == "sqlmodel_session_exec"
    ]
    assert len(exec_sinks) >= 1
    assert exec_sinks[0].discovery_confidence == Confidence.CONFIDENT


def test_r1_import_resolved_login_to_crud(r1_sources: list[tuple[str, bytes]]) -> None:
    _, _, resolve = run_python_pipeline(REPO_KEY, r1_sources)

    login_handler = "sym:app.api.routes.login.login_access_token"
    auth_edge = [
        edge
        for edge in resolve.edges
        if edge.from_symbol_id == login_handler
        and edge.to_symbol_id == "sym:app.crud.authenticate"
        and edge.confidence == Confidence.CONFIDENT
    ]
    assert len(auth_edge) == 1


def test_r1_settings_field_read_sink(r1_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_python_pipeline(REPO_KEY, r1_sources)

    config_sinks = [
        sink
        for sink in bundle.sink_candidates
        if sink.heuristic == "settings_field_read"
        and sink.kind == SinkKind.CONFIG
        and sink.symbol_id == "sym:app.api.routes.login.login_access_token"
    ]
    assert len(config_sinks) == 1
    assert config_sinks[0].operation_hint == "ACCESS_TOKEN_EXPIRE_MINUTES"
    assert config_sinks[0].discovery_confidence == Confidence.CONFIDENT


def test_r1_config_path_hit_clean(r1_index: GraphIndex) -> None:
    request = PathRequest(
        repo=REPO_KEY,
        entry=SymbolRef(qualified_name="app.api.routes.login.login_access_token"),
        toward=["config"],
        include_hypotheses=False,
        max_hops=8,
        max_paths=5,
    )
    result = query_path(r1_index, request)

    assert result.paths
    path = result.paths[0]
    assert path.sink is not None
    assert path.sink.kind == SinkKind.CONFIG
    for hop in path.hops:
        assert hop.confidence == Confidence.CONFIDENT
        assert hop.method != ResolutionMethod.NAME_HEURISTIC
