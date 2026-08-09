"""Chi + sqlx slice — entry and DB sink label candidates (P3 scope 20)."""

from __future__ import annotations

from pathlib import Path

import pytest

from repomagic.stages import Confidence, run_go_pipeline
from repomagic.stages.ir import EntryKind, SinkKind

FIXTURE_ROOT = Path("eval/fixtures/chi-sqlx-slice")
REPO_KEY = "eval/fixtures/chi-sqlx-slice"

CHI_FILES = [
    "internal/handler/handler.go",
    "internal/handler/service.go",
    "internal/handler/register.go",
    "internal/store/store.go",
    "internal/domain/book/usecase/book.go",
    "internal/domain/book/usecase/usecase.go",
    "internal/domain/book/usecase/writer.go",
    "internal/domain/book/usecase/reader.go",
    "internal/domain/book/repository/repository.go",
    "cmd/server/main.go",
]


@pytest.fixture
def chi_sources() -> list[tuple[str, bytes]]:
    return [(path, (FIXTURE_ROOT / path).read_bytes()) for path in CHI_FILES]


def test_chi_create_handler_entry(chi_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_go_pipeline(REPO_KEY, chi_sources)

    create_entries = [
        entry
        for entry in bundle.entry_candidates
        if entry.symbol_id == "sym:handler.Handler.Create"
    ]
    assert len(create_entries) == 1
    entry = create_entries[0]
    assert entry.kind == EntryKind.HTTP_HANDLER
    assert entry.heuristic == "chi_route_method"
    assert entry.discovery_confidence == Confidence.CONFIDENT
    assert entry.route_hint is not None
    assert "/api/v1/book" in entry.route_hint


def test_chi_sqlx_query_row_sink(chi_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_go_pipeline(REPO_KEY, chi_sources)

    exec_sinks = [
        sink
        for sink in bundle.sink_candidates
        if sink.symbol_id == "sym:store.Store.InsertBook"
        and sink.heuristic == "sql_exec_method"
    ]
    assert len(exec_sinks) == 1
    sink = exec_sinks[0]
    assert sink.kind == SinkKind.DB
    assert sink.discovery_confidence == Confidence.CONFIDENT
    assert sink.call_site_id is not None


def test_chi_get_handler_entry(chi_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_go_pipeline(REPO_KEY, chi_sources)

    get_entries = [
        entry
        for entry in bundle.entry_candidates
        if entry.symbol_id == "sym:handler.Handler.Get"
    ]
    assert len(get_entries) == 1
    entry = get_entries[0]
    assert entry.kind == EntryKind.HTTP_HANDLER
    assert entry.heuristic == "chi_route_method"
    assert entry.discovery_confidence == Confidence.CONFIDENT
    assert entry.route_hint is not None
    assert "/api/v1/book" in entry.route_hint


def test_chi_sqlx_get_context_sink(chi_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_go_pipeline(REPO_KEY, chi_sources)

    exec_sinks = [
        sink
        for sink in bundle.sink_candidates
        if sink.symbol_id == "sym:store.Store.SelectBookByID"
        and sink.heuristic == "sql_exec_method"
    ]
    assert len(exec_sinks) == 1
    sink = exec_sinks[0]
    assert sink.kind == SinkKind.DB
    assert sink.discovery_confidence == Confidence.CONFIDENT
    assert sink.call_site_id is not None
