"""R2 pin slice — import-aware edges, interface wiring, and honest unresolved."""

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
    "internal/elasticsearch/task.go",
]

R2_WIRED_FILES = [
    *R2_FILES,
    "internal/service/task.go",
    "cmd/rest-server/main.go",
]


@pytest.fixture
def r2_sources() -> list[tuple[str, bytes]]:
    return [(path, (FIXTURE_ROOT / path).read_bytes()) for path in R2_FILES]


@pytest.fixture
def r2_wired_sources() -> list[tuple[str, bytes]]:
    return [(path, (FIXTURE_ROOT / path).read_bytes()) for path in R2_WIRED_FILES]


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


def test_r2_unwired_emits_name_heuristic_to_elasticsearch(
    r2_sources: list[tuple[str, bytes]],
) -> None:
    _, _, result = run_go_pipeline(REPO_KEY, r2_sources)

    create_task_hypothesis = [
        edge
        for edge in result.edges
        if edge.from_symbol_id == "sym:rest.TaskHandler.CreateTask"
        and edge.to_symbol_id == "sym:elasticsearch.Task.Create"
    ]
    assert len(create_task_hypothesis) == 1
    edge = create_task_hypothesis[0]
    assert edge.confidence == Confidence.HYPOTHESIS
    assert edge.method == ResolutionMethod.NAME_HEURISTIC
    assert edge.evidence.note is not None
    assert "without import or wiring proof" in edge.evidence.note

    create_task_unresolved = [
        item
        for item in result.unresolved
        if item.call_site_id == "cs:internal/rest/task_handler.go:47"
    ]
    assert len(create_task_unresolved) == 1
    assert create_task_unresolved[0].reason == UnresolvedReason.FRAMEWORK_OPAQUE

    confident_from_create_task = [
        edge
        for edge in result.edges
        if edge.from_symbol_id == "sym:rest.TaskHandler.CreateTask"
        and edge.confidence == Confidence.CONFIDENT
    ]
    assert confident_from_create_task == []


def test_r2_wired_create_path_has_no_name_heuristic(
    r2_wired_sources: list[tuple[str, bytes]],
) -> None:
    _, _, result = run_go_pipeline(REPO_KEY, r2_wired_sources)

    create_path_call_sites = {
        "cs:internal/rest/task_handler.go:47",
        "cs:internal/service/task.go:31",
        "cs:internal/postgresql/task.go:47",
    }
    name_heuristic_on_create_path = [
        edge
        for edge in result.edges
        if edge.method == ResolutionMethod.NAME_HEURISTIC
        and edge.call_site_id in create_path_call_sites
    ]
    assert name_heuristic_on_create_path == []


def test_r2_constructor_wiring_emits_field_bindings(
    r2_wired_sources: list[tuple[str, bytes]],
) -> None:
    _, bundle, _ = run_go_pipeline(REPO_KEY, r2_wired_sources)

    assert len(bundle.field_bindings) >= 2
    handler_binding = next(
        binding
        for binding in bundle.field_bindings
        if binding.owner_type == "TaskHandler" and binding.field_name == "svc"
    )
    assert handler_binding.concrete_type == "Task"
    assert handler_binding.concrete_package_id.endswith("/internal/service")

    service_binding = next(
        binding
        for binding in bundle.field_bindings
        if binding.owner_type == "Task" and binding.field_name == "repo"
    )
    assert service_binding.concrete_type == "Task"
    assert service_binding.concrete_package_id.endswith("/internal/postgresql")


def test_r2_wired_create_path_confident(r2_wired_sources: list[tuple[str, bytes]]) -> None:
    _, _, result = run_go_pipeline(REPO_KEY, r2_wired_sources)

    expected_edges = [
        ("sym:rest.TaskHandler.CreateTask", "sym:service.Task.Create"),
        ("sym:service.Task.Create", "sym:postgresql.Task.Create"),
        ("sym:postgresql.Task.Create", "sym:db.Queries.InsertTask"),
    ]
    for from_id, to_id in expected_edges:
        matches = [
            edge
            for edge in result.edges
            if edge.from_symbol_id == from_id and edge.to_symbol_id == to_id
        ]
        assert len(matches) == 1, f"missing edge {from_id} -> {to_id}"
        edge = matches[0]
        assert edge.confidence == Confidence.CONFIDENT
        assert edge.method == ResolutionMethod.IMPORT_RESOLVED

    create_task_unresolved = [
        item
        for item in result.unresolved
        if item.call_site_id == "cs:internal/rest/task_handler.go:47"
    ]
    assert create_task_unresolved == []

    service_create_unresolved = [
        item
        for item in result.unresolved
        if item.call_site_id == "cs:internal/service/task.go:31"
    ]
    assert service_create_unresolved == []
