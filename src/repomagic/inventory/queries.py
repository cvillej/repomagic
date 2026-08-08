"""Postgres inventory queries for MCP tools — docs/INVENTORY_MCP_CONTRACT.md."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from repomagic.inventory.models import File, IndexRun, Repo, Symbol
from repomagic.inventory.models import SymbolKind as InventorySymbolKind
from repomagic.mcp.inventory_contract import (
    FileEntry,
    FindSymbolRequest,
    FindSymbolResult,
    GeneratedField,
    IndexStatus,
    LanguageCount,
    ListFilesRequest,
    ListFilesResult,
    RepoInfoRequest,
    RepoInfoResult,
    SymbolMatch,
)
from repomagic.config import find_repo_root
from repomagic.repos.collect import repo_path
from repomagic.stages.ir import Location, SymbolKind


def _storage_path_prefix(repo_key: str) -> str:
    """Prefix for paths stored relative to the repomagic repo root."""
    root = find_repo_root()
    resolved = repo_path(repo_key).resolve()
    rel = resolved.relative_to(root).as_posix()
    return f"{rel.rstrip('/')}/"


def _to_repo_relative_path(stored_path: str, storage_prefix: str) -> str:
    if stored_path.startswith(storage_prefix):
        return stored_path[len(storage_prefix) :]
    return stored_path


def lookup_repo(session: Session, repo_key: str) -> Repo | None:
    """Resolve an MCP repo handle to an inventory row, or None if unknown."""
    candidates = [repo_key]
    try:
        resolved = str(repo_path(repo_key).resolve())
        if resolved not in candidates:
            candidates.append(resolved)
    except FileNotFoundError:
        pass

    for local_path in candidates:
        repo = session.scalar(select(Repo).where(Repo.local_path == local_path))
        if repo is not None:
            return repo
    return None


def _format_iso8601(value: datetime) -> str:
    text = value.isoformat()
    return text.replace("+00:00", "Z")


def _display_symbol(name: str, receiver: str | None) -> str:
    if receiver:
        return f"{receiver}.{name}"
    return name


def _to_ir_symbol_kind(kind: InventorySymbolKind) -> SymbolKind:
    return SymbolKind(kind.value)


def _index_run_status(status: IndexRun) -> IndexStatus:
    return IndexStatus(status.status.value)


def query_repo_info(session: Session, request: RepoInfoRequest) -> RepoInfoResult:
    repo = lookup_repo(session, request.repo)
    if repo is None:
        return RepoInfoResult(found=False)

    summary: GeneratedField | None = None
    if repo.summary is not None:
        summary = GeneratedField(text=repo.summary)

    last_indexed_at: str | None = None
    index_status: IndexStatus | None = None
    file_count = 0
    languages: list[LanguageCount] = []

    index_run_id = repo.last_successful_index_run_id
    if index_run_id is not None:
        index_run = session.get(IndexRun, index_run_id)
        if index_run is not None:
            if index_run.finished_at is not None:
                last_indexed_at = _format_iso8601(index_run.finished_at)
            index_status = _index_run_status(index_run)

        file_count = session.scalar(
            select(func.count())
            .select_from(File)
            .where(
                File.repo_id == repo.id,
                File.index_run_id == index_run_id,
            )
        ) or 0

        lang_rows = session.execute(
            select(File.language, func.count())
            .where(
                File.repo_id == repo.id,
                File.index_run_id == index_run_id,
            )
            .group_by(File.language)
            .order_by(func.count().desc())
        ).all()
        languages = [
            LanguageCount(language=language, file_count=count)
            for language, count in lang_rows
        ]

    return RepoInfoResult(
        found=True,
        local_path=repo.local_path,
        remote_url=repo.remote_url,
        last_indexed_at=last_indexed_at,
        index_status=index_status,
        file_count=file_count,
        languages=languages,
        summary=summary,
    )


def query_list_files(session: Session, request: ListFilesRequest) -> ListFilesResult:
    repo = lookup_repo(session, request.repo)
    if repo is None:
        return ListFilesResult(found=False)

    index_run_id = repo.last_successful_index_run_id
    if index_run_id is None:
        return ListFilesResult(found=True, files=[])

    storage_prefix = _storage_path_prefix(request.repo)
    normalized_prefix = request.path_prefix.rstrip("/")
    query_prefix = storage_prefix if not normalized_prefix else f"{storage_prefix}{normalized_prefix}"
    stmt = (
        select(File)
        .where(
            File.repo_id == repo.id,
            File.index_run_id == index_run_id,
            File.path.like(f"{query_prefix}%"),
        )
        .order_by(File.path)
        .limit(request.limit)
    )
    files = session.scalars(stmt).all()
    entries = [
        FileEntry(
            path=_to_repo_relative_path(file.path, storage_prefix),
            language=file.language,
            size_bytes=file.size_bytes,
        )
        for file in files
    ]
    return ListFilesResult(found=True, files=entries)


def query_find_symbol(session: Session, request: FindSymbolRequest) -> FindSymbolResult:
    repo = lookup_repo(session, request.repo)
    if repo is None:
        return FindSymbolResult(found=False)

    index_run_id = repo.last_successful_index_run_id
    if index_run_id is None:
        return FindSymbolResult(found=True, matches=[])

    stmt = (
        select(Symbol, File)
        .join(File, Symbol.file_id == File.id)
        .where(
            File.repo_id == repo.id,
            Symbol.index_run_id == index_run_id,
            Symbol.name == request.name,
        )
        .order_by(File.path, Symbol.start_line)
        .limit(request.limit)
    )
    if request.kinds is not None:
        kind_values = [InventorySymbolKind(kind.value) for kind in request.kinds]
        stmt = stmt.where(Symbol.kind.in_(kind_values))

    rows = session.execute(stmt).all()
    storage_prefix = _storage_path_prefix(request.repo)
    matches = [
        SymbolMatch(
            location=Location(
                file=_to_repo_relative_path(file.path, storage_prefix),
                start_line=symbol.start_line,
                end_line=symbol.end_line,
                symbol=_display_symbol(symbol.name, symbol.receiver),
            ),
            name=symbol.name,
            kind=_to_ir_symbol_kind(symbol.kind),
            qualified_name=symbol.qualified_name,
            package_path=symbol.package_path,
        )
        for symbol, file in rows
    ]
    return FindSymbolResult(found=True, matches=matches)


__all__ = [
    "lookup_repo",
    "query_find_symbol",
    "query_list_files",
    "query_repo_info",
]
