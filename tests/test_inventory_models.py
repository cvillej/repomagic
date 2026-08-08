from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from repomagic.inventory.db import inventory_session_scope
from repomagic.inventory.models import (
    File,
    ImportDecl,
    IndexRun,
    IndexRunStatus,
    Repo,
    Symbol,
    SymbolKind,
)


def test_inventory_model_round_trip(inventory_session: Session) -> None:
    repo = Repo(
        local_path="/tmp/example-repo",
        remote_url="https://example.com/repo.git",
        summary="Example repo",
    )
    inventory_session.add(repo)
    inventory_session.flush()

    index_run = IndexRun(
        repo_id=repo.id,
        started_at=datetime(2026, 8, 8, 12, 0, tzinfo=UTC),
        finished_at=datetime(2026, 8, 8, 12, 5, tzinfo=UTC),
        status=IndexRunStatus.SUCCEEDED,
        parse_version="0.1.0",
        extract_version="0.1.0",
        resolve_version="0.1.0",
        stats={"duration_ms": 300000},
    )
    inventory_session.add(index_run)
    inventory_session.flush()

    repo.last_successful_index_run_id = index_run.id
    inventory_session.flush()

    file_row = File(
        repo_id=repo.id,
        path="pkg/handler.go",
        language="go",
        content_hash="abc123",
        size_bytes=1024,
        mtime=datetime(2026, 8, 8, 11, 0, tzinfo=UTC),
        index_run_id=index_run.id,
    )
    inventory_session.add(file_row)
    inventory_session.flush()

    parent_symbol = Symbol(
        file_id=file_row.id,
        index_run_id=index_run.id,
        extract_symbol_id="sym:TaskHandler",
        kind=SymbolKind.TYPE,
        name="TaskHandler",
        qualified_name="handler.TaskHandler",
        package_path="example.com/repo/pkg/handler",
        start_line=10,
        end_line=40,
    )
    inventory_session.add(parent_symbol)
    inventory_session.flush()

    child_symbol = Symbol(
        file_id=file_row.id,
        index_run_id=index_run.id,
        extract_symbol_id="sym:CreateTask",
        kind=SymbolKind.METHOD,
        name="CreateTask",
        qualified_name="handler.TaskHandler.CreateTask",
        package_path="example.com/repo/pkg/handler",
        receiver="TaskHandler",
        start_line=20,
        end_line=35,
        parent_symbol_id=parent_symbol.id,
    )
    inventory_session.add(child_symbol)

    import_decl = ImportDecl(
        file_id=file_row.id,
        index_run_id=index_run.id,
        extract_import_id="imp:fmt",
        imported_path="fmt",
        alias=None,
        is_dot=False,
        is_blank=False,
        start_line=3,
        end_line=3,
    )
    inventory_session.add(import_decl)
    inventory_session.flush()

    inventory_session.refresh(repo)
    inventory_session.refresh(file_row)
    inventory_session.refresh(child_symbol)

    assert repo.last_successful_index_run_id == index_run.id
    assert file_row.repo_id == repo.id
    assert child_symbol.parent_symbol_id == parent_symbol.id
    assert import_decl.imported_path == "fmt"
    assert index_run.status is IndexRunStatus.SUCCEEDED


def test_inventory_session_rolls_back_mutations(
    database_url: str,
    inventory_session: Session,
) -> None:
    local_path = "/tmp/inventory-rollback-test-repo"
    repo = Repo(local_path=local_path)
    inventory_session.add(repo)
    inventory_session.flush()
    repo_id = repo.id

    with inventory_session_scope(database_url) as session:
        assert session.get(Repo, repo_id) is None

    assert inventory_session.scalar(select(Repo).where(Repo.local_path == local_path)) is not None
