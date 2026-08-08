"""Resolve MCP repo keys to inventory repo_id and active index run."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from repomagic.inventory.models import Repo
from repomagic.repos.collect import repo_path


class RepoContextError(ValueError):
    """Raised when a repo cannot be queried from the dual store."""


@dataclass(frozen=True)
class QueryContext:
    repo_key: str
    local_path: str
    repo_id: int
    index_run_id: int


def resolve_query_context(session: Session, repo_key: str) -> QueryContext:
    """Map an MCP ``repo`` string to repo_id and last successful index run."""
    candidates = [repo_key]
    try:
        resolved = str(repo_path(repo_key).resolve())
        if resolved not in candidates:
            candidates.append(resolved)
    except FileNotFoundError:
        pass

    repo: Repo | None = None
    for local_path in candidates:
        repo = session.scalar(select(Repo).where(Repo.local_path == local_path))
        if repo is not None:
            break

    if repo is None:
        msg = f"Repo not indexed: {repo_key}"
        raise FileNotFoundError(msg)

    if repo.last_successful_index_run_id is None:
        msg = f"Repo has no successful index run: {repo_key}"
        raise RepoContextError(msg)

    return QueryContext(
        repo_key=repo_key,
        local_path=repo.local_path,
        repo_id=repo.id,
        index_run_id=repo.last_successful_index_run_id,
    )


__all__ = ["QueryContext", "RepoContextError", "resolve_query_context"]
