"""Inventory writers: repo, index runs, files, symbols, and imports to Postgres."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from repomagic.inventory.models import (
    File,
    ImportDecl,
    IndexRun,
    IndexRunStatus,
    Repo,
    Symbol,
    SymbolKind,
)
from repomagic.stages.ir import ExtractBundle, Import, Symbol as IrSymbol


@dataclass(frozen=True)
class FileIngest:
    path: str
    language: str
    content_hash: str
    size_bytes: int
    mtime: datetime | None = None


def upsert_repo(
    session: Session,
    *,
    local_path: str,
    remote_url: str | None = None,
    summary: str | None = None,
) -> Repo:
    """Upsert a repo row by ``local_path``."""
    repo = session.scalar(select(Repo).where(Repo.local_path == local_path))
    if repo is None:
        repo = Repo(
            local_path=local_path,
            remote_url=remote_url,
            summary=summary,
        )
        session.add(repo)
    else:
        if remote_url is not None:
            repo.remote_url = remote_url
        if summary is not None:
            repo.summary = summary
    session.flush()
    return repo


def start_index_run(
    session: Session,
    *,
    repo_id: int,
    started_at: datetime | None = None,
    parse_version: str | None = None,
    extract_version: str | None = None,
    resolve_version: str | None = None,
) -> IndexRun:
    """Create a new ``running`` index run for a repo."""
    index_run = IndexRun(
        repo_id=repo_id,
        started_at=started_at or datetime.now(tz=UTC),
        status=IndexRunStatus.RUNNING,
        parse_version=parse_version,
        extract_version=extract_version,
        resolve_version=resolve_version,
    )
    session.add(index_run)
    session.flush()
    return index_run


def _upsert_file_row(
    session: Session,
    *,
    repo_id: int,
    index_run_id: int,
    ingest: FileIngest,
) -> File:
    file_row = session.scalar(
        select(File).where(File.repo_id == repo_id, File.path == ingest.path)
    )
    if file_row is None:
        file_row = File(
            repo_id=repo_id,
            path=ingest.path,
            language=ingest.language,
            content_hash=ingest.content_hash,
            size_bytes=ingest.size_bytes,
            mtime=ingest.mtime,
            index_run_id=index_run_id,
        )
        session.add(file_row)
    else:
        file_row.language = ingest.language
        file_row.content_hash = ingest.content_hash
        file_row.size_bytes = ingest.size_bytes
        file_row.mtime = ingest.mtime
        file_row.index_run_id = index_run_id
    session.flush()
    return file_row


def write_files(
    session: Session,
    *,
    repo_id: int,
    index_run_id: int,
    files: Sequence[FileIngest],
) -> dict[str, int]:
    """Upsert file rows from ingest and return ``path -> file.id``."""
    file_ids: dict[str, int] = {}
    for ingest in files:
        file_row = _upsert_file_row(
            session,
            repo_id=repo_id,
            index_run_id=index_run_id,
            ingest=ingest,
        )
        file_ids[ingest.path] = file_row.id
    return file_ids


def _package_path_from_symbol(symbol: IrSymbol) -> str | None:
    if symbol.package_id.startswith("pkg:"):
        return symbol.package_id.removeprefix("pkg:")
    return symbol.package_id or None


def _to_inventory_symbol_kind(kind: IrSymbol) -> SymbolKind:
    return SymbolKind(kind.kind.value)


def _get_or_create_file_id(
    session: Session,
    *,
    repo_id: int,
    index_run_id: int,
    path: str,
    file_ids: Mapping[str, int],
) -> int:
    if path in file_ids:
        return file_ids[path]

    file_row = session.scalar(
        select(File).where(File.repo_id == repo_id, File.path == path)
    )
    if file_row is None:
        raise ValueError(f"inventory file row missing for path: {path}")
    return file_row.id


def _upsert_symbol(
    session: Session,
    *,
    file_id: int,
    index_run_id: int,
    symbol: IrSymbol,
) -> Symbol:
    row = session.scalar(
        select(Symbol).where(
            Symbol.file_id == file_id,
            Symbol.extract_symbol_id == symbol.id,
        )
    )
    if row is None:
        row = Symbol(
            file_id=file_id,
            index_run_id=index_run_id,
            extract_symbol_id=symbol.id,
            kind=_to_inventory_symbol_kind(symbol),
            name=symbol.name,
            qualified_name=symbol.qualified_name,
            package_path=_package_path_from_symbol(symbol),
            receiver=symbol.receiver,
            start_line=symbol.location.start_line,
            end_line=symbol.location.end_line,
        )
        session.add(row)
    else:
        row.index_run_id = index_run_id
        row.kind = _to_inventory_symbol_kind(symbol)
        row.name = symbol.name
        row.qualified_name = symbol.qualified_name
        row.package_path = _package_path_from_symbol(symbol)
        row.receiver = symbol.receiver
        row.start_line = symbol.location.start_line
        row.end_line = symbol.location.end_line
        row.parent_symbol_id = None
    session.flush()
    return row


def _upsert_import(
    session: Session,
    *,
    file_id: int,
    index_run_id: int,
    import_row: Import,
) -> ImportDecl:
    row = session.scalar(
        select(ImportDecl).where(
            ImportDecl.file_id == file_id,
            ImportDecl.extract_import_id == import_row.id,
        )
    )
    if row is None:
        row = ImportDecl(
            file_id=file_id,
            index_run_id=index_run_id,
            extract_import_id=import_row.id,
            imported_path=import_row.imported_path,
            alias=import_row.alias,
            is_dot=import_row.is_dot,
            is_blank=import_row.is_blank,
            start_line=import_row.location.start_line,
            end_line=import_row.location.end_line,
        )
        session.add(row)
    else:
        row.index_run_id = index_run_id
        row.imported_path = import_row.imported_path
        row.alias = import_row.alias
        row.is_dot = import_row.is_dot
        row.is_blank = import_row.is_blank
        row.start_line = import_row.location.start_line
        row.end_line = import_row.location.end_line
    session.flush()
    return row


def write_extract(
    session: Session,
    *,
    repo_id: int,
    index_run_id: int,
    bundle: ExtractBundle,
    file_ids: Mapping[str, int] | None = None,
    file_updates: Sequence[FileIngest] | None = None,
) -> None:
    """Persist symbols and imports from an extract bundle.

    Optionally refresh file metadata before symbol/import upserts.
    Caller owns the transaction boundary.
    """
    path_to_file_id = dict(file_ids or {})
    if file_updates:
        for ingest in file_updates:
            file_row = _upsert_file_row(
                session,
                repo_id=repo_id,
                index_run_id=index_run_id,
                ingest=ingest,
            )
            path_to_file_id[ingest.path] = file_row.id

    symbol_rows: dict[str, Symbol] = {}
    for symbol in bundle.symbols:
        file_id = _get_or_create_file_id(
            session,
            repo_id=repo_id,
            index_run_id=index_run_id,
            path=symbol.location.file,
            file_ids=path_to_file_id,
        )
        symbol_rows[symbol.id] = _upsert_symbol(
            session,
            file_id=file_id,
            index_run_id=index_run_id,
            symbol=symbol,
        )

    for symbol in bundle.symbols:
        if symbol.parent_symbol_id is None:
            continue
        parent = symbol_rows.get(symbol.parent_symbol_id)
        child = symbol_rows.get(symbol.id)
        if parent is None or child is None:
            continue
        child.parent_symbol_id = parent.id
    session.flush()

    for import_row in bundle.imports:
        file_id = _get_or_create_file_id(
            session,
            repo_id=repo_id,
            index_run_id=index_run_id,
            path=import_row.file,
            file_ids=path_to_file_id,
        )
        _upsert_import(
            session,
            file_id=file_id,
            index_run_id=index_run_id,
            import_row=import_row,
        )


def finish_index_run(
    session: Session,
    *,
    repo_id: int,
    index_run_id: int,
    status: IndexRunStatus,
    error_message: str | None = None,
    stats: dict[str, Any] | None = None,
    finished_at: datetime | None = None,
) -> None:
    """Mark an index run complete and update repo last-success pointer on success."""
    index_run = session.get(IndexRun, index_run_id)
    if index_run is None:
        raise ValueError(f"index run not found: {index_run_id}")
    if index_run.repo_id != repo_id:
        raise ValueError(
            f"index run {index_run_id} does not belong to repo {repo_id}"
        )

    index_run.status = status
    index_run.finished_at = finished_at or datetime.now(tz=UTC)
    index_run.error_message = error_message
    if stats is not None:
        index_run.stats = stats

    if status == IndexRunStatus.SUCCEEDED:
        repo = session.get(Repo, repo_id)
        if repo is None:
            raise ValueError(f"repo not found: {repo_id}")
        repo.last_successful_index_run_id = index_run_id

    session.flush()


__all__ = [
    "FileIngest",
    "finish_index_run",
    "start_index_run",
    "upsert_repo",
    "write_extract",
    "write_files",
]
