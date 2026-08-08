"""R2 pin slice — import-aware InsertTask hop and honest interface unresolved."""

from __future__ import annotations

from pathlib import Path

import pytest

from repomagic.stages import (
    Confidence,
    ResolutionMethod,
    UnresolvedReason,
    run_go_pipeline,
)

FIXTURE_ROOT = Path("eval/fixtures/r2-slice")
REPO_KEY = "eval/fixtures/r2-slice"

R2_FILES = [
    "internal/postgresql/task.go",
    "internal/postgresql/db/tasks.sql.go",
    "internal/rest/task_handler.go",
]


@pytest.fixture
def r2_sources() -> list[tuple[str, bytes]]:
    return [(path, (FIXTURE_ROOT / path).read_bytes()) for path in R2_FILES]


def test_r2_insert_task_import_resolved(r2_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, result = run_go_pipeline(REPO_KEY, r2_sources)

    create_edges = [
        edge
        for edge in result.edges
        if edge.from_symbol_id == "sym:postgresql.Task.Create"
        and edge.to_symbol_id == "sym:db.Queries.InsertTask"
    ]
    assert len(create_edges) == 1
    edge = create_edges[0]
    assert edge.confidence == Confidence.CONFIDENT
    assert edge.method == ResolutionMethod.IMPORT_RESOLVED
    assert edge.evidence.import_id is not None
    assert "internal/postgresql/db" in edge.evidence.import_id

    call_site_ids = {call_site.id for call_site in bundle.call_sites}
    assert edge.call_site_id in call_site_ids


def test_r2_interface_field_create_stays_unresolved(r2_sources: list[tuple[str, bytes]]) -> None:
    _, _, result = run_go_pipeline(REPO_KEY, r2_sources)

    create_task_unresolved = [
        item
        for item in result.unresolved
        if item.call_site_id == "cs:internal/rest/task_handler.go:47"
    ]
    assert len(create_task_unresolved) == 1
    unresolved = create_task_unresolved[0]
    assert unresolved.reason == UnresolvedReason.FRAMEWORK_OPAQUE
    assert unresolved.note is not None
    assert "TaskService" in unresolved.note

    confident_to_service_create = [
        edge
        for edge in result.edges
        if edge.from_symbol_id == "sym:rest.TaskHandler.CreateTask"
        and "service" in edge.to_symbol_id.lower()
    ]
    assert confident_to_service_create == []
