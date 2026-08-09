"""Unit tests for Zoekt cheap reindex (P16 scope 846)."""

from __future__ import annotations

from pathlib import Path

import pytest

from repomagic.zoekt.index import (
    compute_tree_fingerprint,
    fingerprint_path,
    index_repo,
    load_stored_fingerprint,
    write_stored_fingerprint,
)


def _write_tree(root: Path, name: str, content: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


@pytest.fixture
def repo_a(tmp_path: Path) -> Path:
    tree = tmp_path / "repo-a"
    _write_tree(tree, "main.go", 'package main\n\nfunc Alpha() {}\n')
    return tree


@pytest.fixture
def repo_b(tmp_path: Path) -> Path:
    tree = tmp_path / "repo-b"
    _write_tree(tree, "main.go", 'package main\n\nfunc Beta() {}\n')
    return tree


@pytest.fixture
def index_dir(tmp_path: Path) -> Path:
    path = tmp_path / "zoekt-index"
    path.mkdir()
    return path


def test_compute_tree_fingerprint_stable(repo_a: Path) -> None:
    first = compute_tree_fingerprint(repo_a)
    second = compute_tree_fingerprint(repo_a)
    assert first == second


def test_compute_tree_fingerprint_changes_on_edit(repo_a: Path) -> None:
    before = compute_tree_fingerprint(repo_a)
    (repo_a / "main.go").write_text('package main\n\nfunc AlphaChanged() {}\n', encoding="utf-8")
    after = compute_tree_fingerprint(repo_a)
    assert before != after


def test_index_repo_skips_when_unchanged(repo_a: Path, index_dir: Path) -> None:
    docker_calls: list[list[str]] = []

    def fake_docker(command: list[str]) -> None:
        docker_calls.append(command)

    first = index_repo(str(repo_a), index_dir=index_dir, run_docker=fake_docker)
    assert first.skipped is False
    assert first.repo_name == str(repo_a.resolve())
    assert len(docker_calls) == 1

    second = index_repo(str(repo_a), index_dir=index_dir, run_docker=fake_docker)
    assert second.skipped is True
    assert second.repo_name == first.repo_name
    assert len(docker_calls) == 1


def test_index_repo_reindexes_after_mutation(repo_a: Path, index_dir: Path) -> None:
    docker_calls: list[list[str]] = []

    def fake_docker(command: list[str]) -> None:
        docker_calls.append(command)

    index_repo(str(repo_a), index_dir=index_dir, run_docker=fake_docker)
    (repo_a / "main.go").write_text('package main\n\nfunc AlphaChanged() {}\n', encoding="utf-8")

    result = index_repo(str(repo_a), index_dir=index_dir, run_docker=fake_docker)
    assert result.skipped is False
    assert len(docker_calls) == 2


def test_fingerprint_isolation_between_repos(
    repo_a: Path,
    repo_b: Path,
    index_dir: Path,
) -> None:
    repo_a_name = str(repo_a.resolve())
    repo_b_name = str(repo_b.resolve())

    index_repo(repo_b_name, index_dir=index_dir, run_docker=lambda _cmd: None)
    b_fingerprint_path = fingerprint_path(index_dir, repo_b_name)
    assert b_fingerprint_path.is_file()

    index_repo(repo_a_name, index_dir=index_dir, run_docker=lambda _cmd: None)
    assert b_fingerprint_path.is_file()
    assert load_stored_fingerprint(index_dir, repo_b_name) is not None
    assert load_stored_fingerprint(index_dir, repo_a_name) is not None


def test_write_and_load_stored_fingerprint(index_dir: Path) -> None:
    write_stored_fingerprint(index_dir, "eval/fixtures/a", "abc123")
    assert load_stored_fingerprint(index_dir, "eval/fixtures/a") == "abc123"
    assert load_stored_fingerprint(index_dir, "eval/fixtures/b") is None


def test_index_repo_git_uses_zoekt_git_index(tmp_path: Path, index_dir: Path) -> None:
    import os
    import subprocess

    repo = tmp_path / "git-fixture"
    repo.mkdir()
    (repo / "main.go").write_text("package main\n\nfunc GitIndexed() {}\n", encoding="utf-8")
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "add", "main.go"], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "init"],
        cwd=repo,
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
    docker_calls: list[list[str]] = []

    def fake_docker(command: list[str]) -> None:
        docker_calls.append(command)

    result = index_repo(str(repo.resolve()), index_dir=index_dir, run_docker=fake_docker)
    assert result.skipped is False
    assert result.index_mode == "git"
    assert result.revision is not None
    assert len(docker_calls) == 1
    assert "zoekt-git-index" in docker_calls[0]
    assert "-branches" in docker_calls[0]

    second = index_repo(str(repo.resolve()), index_dir=index_dir, run_docker=fake_docker)
    assert second.skipped is True
    assert len(docker_calls) == 1
