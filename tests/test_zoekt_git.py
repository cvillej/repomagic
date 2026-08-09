"""Unit tests for git helpers used by commit-aware Zoekt (P20)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from repomagic.zoekt.git import (
    GitError,
    is_git_checkout,
    read_file_at_revision,
    resolve_git_revision,
)


def _init_repo(path: Path, content: str) -> str:
    path.mkdir(parents=True, exist_ok=True)
    (path / "main.go").write_text(content, encoding="utf-8")
    subprocess.run(["git", "init"], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "add", "main.go"], cwd=path, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "init"],
        cwd=path,
        check=True,
        capture_output=True,
        env={
            **os.environ,
            "GIT_AUTHOR_NAME": "test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        },
    )
    completed = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=path,
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def test_is_git_checkout(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    assert is_git_checkout(repo) is False
    _init_repo(repo, "package main\n")
    assert is_git_checkout(repo) is True


def test_resolve_git_revision_head(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    head = _init_repo(repo, "package main\n")
    assert resolve_git_revision(repo) == head


def test_read_file_at_revision(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    head = _init_repo(repo, "package main\n\nfunc Alpha() {}\n")
    text = read_file_at_revision(repo, head, "main.go")
    assert "func Alpha()" in text


def test_read_file_at_revision_missing(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    head = _init_repo(repo, "package main\n")
    with pytest.raises(FileNotFoundError):
        read_file_at_revision(repo, head, "missing.go")


def test_resolve_git_revision_invalid(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _init_repo(repo, "package main\n")
    with pytest.raises(GitError):
        resolve_git_revision(repo, "not-a-ref")
