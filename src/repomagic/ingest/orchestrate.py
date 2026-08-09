"""Dual-store ingest orchestration: pipeline → inventory + structure writers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from neo4j import Session as Neo4jSession
from sqlalchemy.orm import Session

from repomagic.graph.writers import delete_repo_structure, write_structure_run
from repomagic.inventory.models import IndexRunStatus
from repomagic.inventory.writers import (
    FileIngest,
    finish_index_run,
    start_index_run,
    upsert_repo,
    write_extract,
    write_files,
)
from repomagic.repos.collect import collect_repo_sources, repo_path
from repomagic.stages.go.pipeline import run_go_pipeline
from repomagic.stages.ir import ExtractBundle, ParseUnit, ResolveResult
from repomagic.stages.java.pipeline import run_java_pipeline
from repomagic.stages.python.pipeline import run_python_pipeline
from repomagic.stages.typescript.pipeline import run_typescript_pipeline


@dataclass(frozen=True)
class IngestResult:
    repo_id: int
    index_run_id: int
    status: IndexRunStatus


def _file_ingests_from_parse_units(
    parse_units: list[ParseUnit],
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


def _run_pipeline(
    repo_key: str,
    language: str,
    sources: list[tuple[str, bytes]],
) -> tuple[list[ParseUnit], ExtractBundle, ResolveResult]:
    if language == "go":
        return run_go_pipeline(repo_key, sources)
    if language == "python":
        return run_python_pipeline(repo_key, sources)
    if language == "java":
        return run_java_pipeline(repo_key, sources)
    return run_typescript_pipeline(repo_key, sources)


def ingest_repo(
    repo_key: str,
    *,
    repo_root: Path | None = None,
    pg_session: Session,
    neo4j_session: Neo4jSession,
    remote_url: str | None = None,
) -> IngestResult:
    """Run parse→extract→resolve and persist inventory + structure for a local repo.

    Caller owns the Postgres and Neo4j session/transaction boundaries.
    """
    local_path = str(repo_path(repo_key, repo_root=repo_root).resolve())

    language, sources = collect_repo_sources(repo_key, repo_root=repo_root)
    parse_units, bundle, resolve_result = _run_pipeline(repo_key, language, sources)

    repo_id: int | None = None
    index_run_id: int | None = None

    try:
        repo = upsert_repo(
            pg_session,
            local_path=local_path,
            remote_url=remote_url,
        )
        repo_id = repo.id

        index_run = start_index_run(pg_session, repo_id=repo_id)
        index_run_id = index_run.id

        file_ingests = _file_ingests_from_parse_units(parse_units, sources)
        file_ids = write_files(
            pg_session,
            repo_id=repo_id,
            index_run_id=index_run_id,
            files=file_ingests,
        )
        write_extract(
            pg_session,
            repo_id=repo_id,
            index_run_id=index_run_id,
            bundle=bundle,
            file_ids=file_ids,
            file_updates=file_ingests,
        )

        delete_repo_structure(neo4j_session, repo_id)
        write_structure_run(
            neo4j_session,
            pg_session,
            repo_id=repo_id,
            index_run_id=index_run_id,
            symbols=bundle.symbols,
            entry_candidates=bundle.entry_candidates,
            sink_candidates=bundle.sink_candidates,
            resolve_result=resolve_result,
            imports=bundle.imports,
            file_languages={ingest.path: ingest.language for ingest in file_ingests},
        )

        finish_index_run(
            pg_session,
            repo_id=repo_id,
            index_run_id=index_run_id,
            status=IndexRunStatus.SUCCEEDED,
            stats={
                "files": len(file_ids),
                "symbols": len(bundle.symbols),
                "edges": len(resolve_result.edges),
                "imports": len(bundle.imports),
            },
        )

        return IngestResult(
            repo_id=repo_id,
            index_run_id=index_run_id,
            status=IndexRunStatus.SUCCEEDED,
        )
    except Exception as exc:
        if repo_id is not None and index_run_id is not None:
            finish_index_run(
                pg_session,
                repo_id=repo_id,
                index_run_id=index_run_id,
                status=IndexRunStatus.FAILED,
                error_message=str(exc),
            )
        raise
