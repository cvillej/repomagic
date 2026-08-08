"""R2 pin slice — entry and DB sink label candidates (P3 scope 20)."""

from __future__ import annotations

from pathlib import Path

import pytest

from repomagic.stages import Confidence, run_go_pipeline
from repomagic.stages.ir import EntryKind, SinkKind

FIXTURE_ROOT = Path("eval/fixtures/r2-slice")
REPO_KEY = "eval/fixtures/r2-slice"

R2_FILES = [
    "internal/postgresql/task.go",
    "internal/postgresql/db/tasks.sql.go",
    "internal/rest/task_handler.go",
    "internal/rest/server.gen.go",
]


@pytest.fixture
def r2_sources() -> list[tuple[str, bytes]]:
    return [(path, (FIXTURE_ROOT / path).read_bytes()) for path in R2_FILES]


def test_r2_create_task_openapi_entry(r2_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_go_pipeline(REPO_KEY, r2_sources)

    create_task_entries = [
        entry
        for entry in bundle.entry_candidates
        if entry.symbol_id == "sym:rest.TaskHandler.CreateTask"
    ]
    assert len(create_task_entries) == 1
    entry = create_task_entries[0]
    assert entry.kind == EntryKind.HTTP_HANDLER
    assert entry.heuristic == "openapi_server_interface"
    assert entry.discovery_confidence == Confidence.CONFIDENT


def test_r2_insert_task_generated_query_sink(r2_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_go_pipeline(REPO_KEY, r2_sources)

    insert_sinks = [
        sink
        for sink in bundle.sink_candidates
        if sink.symbol_id == "sym:db.Queries.InsertTask" and sink.call_site_id is None
    ]
    assert len(insert_sinks) == 1
    sink = insert_sinks[0]
    assert sink.kind == SinkKind.DB
    assert sink.heuristic == "generated_query_func"
    assert sink.discovery_confidence == Confidence.CONFIDENT
    assert sink.operation_hint == "INSERT"


def test_r2_insert_task_sql_exec_call_site(r2_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_go_pipeline(REPO_KEY, r2_sources)

    exec_sinks = [
        sink
        for sink in bundle.sink_candidates
        if sink.symbol_id == "sym:db.Queries.InsertTask" and sink.heuristic == "sql_exec_method"
    ]
    assert len(exec_sinks) >= 1
    assert all(sink.discovery_confidence == Confidence.CONFIDENT for sink in exec_sinks)


def test_r2_no_confident_db_sink_on_handler(r2_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_go_pipeline(REPO_KEY, r2_sources)

    handler_db = [
        sink
        for sink in bundle.sink_candidates
        if "TaskHandler" in sink.symbol_id
        and sink.discovery_confidence == Confidence.CONFIDENT
        and sink.kind == SinkKind.DB
    ]
    assert handler_db == []
