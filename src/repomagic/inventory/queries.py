"""Postgres inventory queries for MCP tools — docs/INVENTORY_MCP_CONTRACT.md."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from repomagic.inventory.models import File, ImportDecl, IndexRun, Repo, Symbol
from repomagic.inventory.models import IndexRunStatus as InventoryIndexRunStatus
from repomagic.inventory.models import SymbolKind as InventorySymbolKind
from repomagic.mcp.inventory_contract import (
    FileEntry,
    FindSymbolRequest,
    FindSymbolResult,
    GeneratedField,
    ImportEntry,
    IndexRunEntry,
    IndexStatus,
    LanguageCount,
    ListFilesRequest,
    ListFilesResult,
    ListImportsRequest,
    ListImportsResult,
    ListIndexRunsRequest,
    ListIndexRunsResult,
    RepoInfoRequest,
    RepoInfoResult,
    SymbolMatch,
)
from repomagic.repos.collect import repo_path
from repomagic.stages.ir import Location, SymbolKind


def _normalize_path_prefix(path_prefix: str) -> str:
    return path_prefix.strip().strip("/")


def _file_path_matches_prefix(stored_path: str, path_prefix: str) -> bool:
    normalized = _normalize_path_prefix(path_prefix)
    if not normalized:
        return True
    return stored_path == normalized or stored_path.startswith(f"{normalized}/")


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

    normalized_prefix = _normalize_path_prefix(request.path_prefix)
    stmt = (
        select(File)
        .where(
            File.repo_id == repo.id,
            File.index_run_id == index_run_id,
        )
        .order_by(File.path)
        .limit(request.limit)
    )
    files = [
        file
        for file in session.scalars(stmt).all()
        if _file_path_matches_prefix(file.path, normalized_prefix)
    ]
    entries = [
        FileEntry(
            path=file.path,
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
    matches = [
        SymbolMatch(
            location=Location(
                file=file.path,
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


def query_list_imports(session: Session, request: ListImportsRequest) -> ListImportsResult:
    repo = lookup_repo(session, request.repo)
    if repo is None:
        return ListImportsResult(found=False)

    index_run_id = repo.last_successful_index_run_id
    if index_run_id is None:
        return ListImportsResult(found=True, imports=[])

    normalized_prefix = _normalize_path_prefix(request.path_prefix)
    stmt = (
        select(ImportDecl, File)
        .join(File, ImportDecl.file_id == File.id)
        .where(
            File.repo_id == repo.id,
            ImportDecl.index_run_id == index_run_id,
        )
        .order_by(File.path, ImportDecl.start_line)
        .limit(request.limit)
    )
    rows = session.execute(stmt).all()
    imports: list[ImportEntry] = []
    for import_decl, file in rows:
        if not _file_path_matches_prefix(file.path, normalized_prefix):
            continue
        imports.append(
            ImportEntry(
                file=file.path,
                imported_path=import_decl.imported_path,
                alias=import_decl.alias,
                is_dot=import_decl.is_dot,
                is_blank=import_decl.is_blank,
                start_line=import_decl.start_line,
                end_line=import_decl.end_line,
            )
        )
    return ListImportsResult(found=True, imports=imports)


def query_list_index_runs(
    session: Session,
    request: ListIndexRunsRequest,
) -> ListIndexRunsResult:
    repo = lookup_repo(session, request.repo)
    if repo is None:
        return ListIndexRunsResult(found=False)

    stmt = (
        select(IndexRun)
        .where(IndexRun.repo_id == repo.id)
        .order_by(IndexRun.started_at.desc())
        .limit(request.limit)
    )
    if request.status is not None:
        status_value = InventoryIndexRunStatus(request.status.value)
        stmt = stmt.where(IndexRun.status == status_value)

    runs = [
        IndexRunEntry(
            id=index_run.id,
            status=_index_run_status(index_run),
            started_at=_format_iso8601(index_run.started_at),
            finished_at=(
                _format_iso8601(index_run.finished_at)
                if index_run.finished_at is not None
                else None
            ),
            error_message=index_run.error_message,
            is_current=index_run.id == repo.last_successful_index_run_id,
        )
        for index_run in session.scalars(stmt).all()
    ]
    return ListIndexRunsResult(found=True, runs=runs)


__all__ = [
    "lookup_repo",
    "query_find_symbol",
    "query_list_files",
    "query_list_imports",
    "query_list_index_runs",
    "query_repo_info",
]
