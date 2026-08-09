"""Git helpers for commit-aware Zoekt indexing and read_chunk."""

from __future__ import annotations

import subprocess
from pathlib import Path


class GitError(RuntimeError):
    """Raised when a git command fails."""


def is_git_checkout(repo_tree: Path) -> bool:
    """Return True when ``repo_tree`` is a git working tree."""
    git_dir = repo_tree / ".git"
    return git_dir.exists()


def resolve_git_revision(repo_tree: Path, revision: str | None = None) -> str:
    """Resolve a git ref to a full SHA; default is HEAD."""
    ref = revision if revision is not None and revision.strip() else "HEAD"
    try:
        completed = subprocess.run(
            ["git", "-C", str(repo_tree), "rev-parse", ref],
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as exc:
        msg = f"Unable to resolve git revision {ref!r} in {repo_tree}: {exc.stderr.strip()}"
        raise GitError(msg) from exc
    sha = completed.stdout.strip()
    if not sha:
        msg = f"Empty git revision for {ref!r} in {repo_tree}"
        raise GitError(msg)
    return sha


def read_file_at_revision(repo_tree: Path, revision: str, file_path: str) -> str:
    """Read ``file_path`` from ``repo_tree`` at ``revision`` via ``git show``."""
    spec = f"{revision}:{file_path.lstrip('/')}"
    try:
        completed = subprocess.run(
            ["git", "-C", str(repo_tree), "show", spec],
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as exc:
        stderr = exc.stderr.strip()
        if "exists on disk, but not in" in stderr or "does not exist" in stderr:
            msg = f"File not found at revision: {file_path}"
            raise FileNotFoundError(msg) from exc
        msg = f"git show failed for {spec}: {stderr}"
        raise GitError(msg) from exc
    return completed.stdout


__all__ = [
    "GitError",
    "is_git_checkout",
    "read_file_at_revision",
    "resolve_git_revision",
]
