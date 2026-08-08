from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from repomagic.inventory.models import File, ImportDecl, IndexRunStatus, Repo, Symbol
from repomagic.inventory.writers import (
    FileIngest,
    finish_index_run,
    start_index_run,
    upsert_repo,
    write_extract,
    write_files,
)
from repomagic.stages import run_same_file_pipeline

CONTROL_FILE = "eval/fixtures/same-file-chain/chain.go"
REPO_KEY = "eval/fixtures/same-file-chain"
LOCAL_PATH = "/tmp/inventory-writer-test-repo"


def _file_ingests_from_parse_units(
    parse_units: list[object],
    sources: list[tuple[str, bytes]],
) -> list[FileIngest]:
    size_by_path = {path: len(source) for path, source in sources}
    return [
        FileIngest(
            path=unit.file,
            language=unit.language,
            content_hash=unit.content_hash,
            size_bytes=size_by_path[unit.file],
        )
        for unit in parse_units
    ]


@pytest.fixture
def same_file_chain() -> tuple[list[object], object, object]:
    source = Path(CONTROL_FILE).read_bytes()
    sources = [(CONTROL_FILE, source)]
    parse_units, bundle, result = run_same_file_pipeline(REPO_KEY, sources)
    return parse_units, bundle, result


def test_inventory_writers_same_file_chain_happy_path(
    inventory_session: Session,
    same_file_chain: tuple[list[object], object, object],
) -> None:
    parse_units, bundle, _ = same_file_chain
    sources = [(CONTROL_FILE, Path(CONTROL_FILE).read_bytes())]

    repo = upsert_repo(
        inventory_session,
        local_path=LOCAL_PATH,
        remote_url="https://example.com/inventory-writer-test.git",
    )
    index_run = start_index_run(
        inventory_session,
        repo_id=repo.id,
        started_at=datetime(2026, 8, 8, 12, 0, tzinfo=UTC),
    )
    file_ids = write_files(
        inventory_session,
        repo_id=repo.id,
        index_run_id=index_run.id,
        files=_file_ingests_from_parse_units(parse_units, sources),
    )
    write_extract(
        inventory_session,
        repo_id=repo.id,
        index_run_id=index_run.id,
        bundle=bundle,
        file_ids=file_ids,
        file_updates=_file_ingests_from_parse_units(parse_units, sources),
    )
    finish_index_run(
        inventory_session,
        repo_id=repo.id,
        index_run_id=index_run.id,
        status=IndexRunStatus.SUCCEEDED,
        finished_at=datetime(2026, 8, 8, 12, 5, tzinfo=UTC),
        stats={"files": len(file_ids), "symbols": len(bundle.symbols)},
    )

    inventory_session.refresh(repo)
    inventory_session.refresh(index_run)
    assert repo.last_successful_index_run_id == index_run.id
    assert index_run.status == IndexRunStatus.SUCCEEDED

    file_row = inventory_session.scalar(
        select(File).where(File.repo_id == repo.id, File.path == CONTROL_FILE)
    )
    assert file_row is not None
    assert file_row.language == "go"
    assert file_row.size_bytes == len(sources[0][1])

    symbol_names = {
        row.name
        for row in inventory_session.scalars(
            select(Symbol).where(Symbol.index_run_id == index_run.id)
        )
    }
    assert symbol_names == {"Entry", "Mid", "SinkDB"}

    import_count = len(
        inventory_session.scalars(
            select(ImportDecl).where(ImportDecl.index_run_id == index_run.id)
        ).all()
    )
    assert import_count == 0


def test_upsert_repo_idempotent(inventory_session: Session) -> None:
    first = upsert_repo(
        inventory_session,
        local_path=LOCAL_PATH,
        remote_url="https://example.com/first.git",
    )
    second = upsert_repo(
        inventory_session,
        local_path=LOCAL_PATH,
        remote_url="https://example.com/second.git",
    )
    assert first.id == second.id
    assert second.remote_url == "https://example.com/second.git"


def test_finish_index_run_failed_does_not_update_last_success(
    inventory_session: Session,
    same_file_chain: tuple[list[object], object, object],
) -> None:
    parse_units, bundle, _ = same_file_chain
    sources = [(CONTROL_FILE, Path(CONTROL_FILE).read_bytes())]

    repo = upsert_repo(inventory_session, local_path=LOCAL_PATH)
    success_run = start_index_run(
        inventory_session,
        repo_id=repo.id,
        started_at=datetime(2026, 8, 8, 11, 0, tzinfo=UTC),
    )
    write_files(
        inventory_session,
        repo_id=repo.id,
        index_run_id=success_run.id,
        files=_file_ingests_from_parse_units(parse_units, sources),
    )
    write_extract(
        inventory_session,
        repo_id=repo.id,
        index_run_id=success_run.id,
        bundle=bundle,
    )
    finish_index_run(
        inventory_session,
        repo_id=repo.id,
        index_run_id=success_run.id,
        status=IndexRunStatus.SUCCEEDED,
        finished_at=datetime(2026, 8, 8, 11, 5, tzinfo=UTC),
    )

    failed_run = start_index_run(
        inventory_session,
        repo_id=repo.id,
        started_at=datetime(2026, 8, 8, 12, 0, tzinfo=UTC),
    )
    finish_index_run(
        inventory_session,
        repo_id=repo.id,
        index_run_id=failed_run.id,
        status=IndexRunStatus.FAILED,
        error_message="extract failed",
        finished_at=datetime(2026, 8, 8, 12, 1, tzinfo=UTC),
    )

    inventory_session.refresh(repo)
    assert repo.last_successful_index_run_id == success_run.id


def test_inventory_writers_rerun_upserts_by_natural_keys(
    inventory_session: Session,
    same_file_chain: tuple[list[object], object, object],
) -> None:
    parse_units, bundle, _ = same_file_chain
    sources = [(CONTROL_FILE, Path(CONTROL_FILE).read_bytes())]
    files = _file_ingests_from_parse_units(parse_units, sources)

    repo = upsert_repo(inventory_session, local_path=LOCAL_PATH)
    first_run = start_index_run(
        inventory_session,
        repo_id=repo.id,
        started_at=datetime(2026, 8, 8, 10, 0, tzinfo=UTC),
    )
    first_file_ids = write_files(
        inventory_session,
        repo_id=repo.id,
        index_run_id=first_run.id,
        files=files,
    )
    write_extract(
        inventory_session,
        repo_id=repo.id,
        index_run_id=first_run.id,
        bundle=bundle,
        file_ids=first_file_ids,
    )
    finish_index_run(
        inventory_session,
        repo_id=repo.id,
        index_run_id=first_run.id,
        status=IndexRunStatus.SUCCEEDED,
        finished_at=datetime(2026, 8, 8, 10, 5, tzinfo=UTC),
    )

    second_run = start_index_run(
        inventory_session,
        repo_id=repo.id,
        started_at=datetime(2026, 8, 8, 11, 0, tzinfo=UTC),
    )
    second_file_ids = write_files(
        inventory_session,
        repo_id=repo.id,
        index_run_id=second_run.id,
        files=files,
    )
    write_extract(
        inventory_session,
        repo_id=repo.id,
        index_run_id=second_run.id,
        bundle=bundle,
        file_ids=second_file_ids,
    )
    finish_index_run(
        inventory_session,
        repo_id=repo.id,
        index_run_id=second_run.id,
        status=IndexRunStatus.SUCCEEDED,
        finished_at=datetime(2026, 8, 8, 11, 5, tzinfo=UTC),
    )

    file_rows = inventory_session.scalars(
        select(File).where(File.repo_id == repo.id)
    ).all()
    assert len(file_rows) == 1
    assert first_file_ids[CONTROL_FILE] == second_file_ids[CONTROL_FILE]

    symbol_rows = inventory_session.scalars(
        select(Symbol).where(Symbol.file_id == file_rows[0].id)
    ).all()
    assert len(symbol_rows) == 3
    assert {row.name for row in symbol_rows} == {"Entry", "Mid", "SinkDB"}

    inventory_session.refresh(repo)
    assert repo.last_successful_index_run_id == second_run.id

    repo_count = inventory_session.scalar(
        select(Repo).where(Repo.local_path == LOCAL_PATH)
    )
    assert repo_count is not None
