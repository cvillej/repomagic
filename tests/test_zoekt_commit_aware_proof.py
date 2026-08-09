"""Live Zoekt proof for P20 commit-aware search (scope 973)."""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

import pytest

from repomagic.config import load_settings
from repomagic.mcp.zoekt_contract import ReadChunkRequest, SearchRequest
from repomagic.zoekt.client import ZoektClient, create_zoekt_client
from repomagic.zoekt.index import index_repo, resolve_zoekt_query_name
from repomagic.zoekt.queries import query_read_chunk, query_search, repo_is_indexed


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


def _wait_indexed(client: ZoektClient, zoekt_name: str, *, timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if repo_is_indexed(client, zoekt_name):
            return
        time.sleep(0.5)
    pytest.fail(f"Zoekt did not list indexed repo {zoekt_name!r} in time")


@pytest.fixture
def zoekt_client() -> ZoektClient:
    settings = load_settings()
    client = create_zoekt_client(settings=settings)
    if not client.is_available():
        pytest.skip(f"Zoekt not available at {settings.zoekt_url}")
    return zoekt_client


@pytest.fixture
def git_repo_at_revision(tmp_path: Path) -> tuple[str, str]:
    repo = tmp_path / "commit-aware-fixture"
    revision = _init_repo(repo, "package main\n\nfunc OriginalAlpha() {}\n")
    repo_key = str(repo.resolve())
    indexed = index_repo(repo_key)
    assert indexed.skipped is False
    assert indexed.index_mode == "git"
    assert indexed.revision == revision
    return repo_key, revision


def test_commit_aware_search_and_read_at_indexed_revision(
    zoekt_client: ZoektClient,
    git_repo_at_revision: tuple[str, str],
) -> None:
    repo_key, revision = git_repo_at_revision
    zoekt_name = resolve_zoekt_query_name(repo_key)
    _wait_indexed(zoekt_client, zoekt_name)

    search_result = query_search(
        zoekt_client,
        SearchRequest(repo=repo_key, query="OriginalAlpha", revision=revision, limit=10),
    )
    assert search_result.found is True, search_result.error
    assert search_result.hits
    hit = search_result.hits[0]
    assert hit.revision == revision
    assert "OriginalAlpha" in hit.snippet

    read_result = query_read_chunk(
        ReadChunkRequest(
            repo=repo_key,
            file=hit.location.file,
            start_line=hit.location.start_line,
            revision=revision,
        )
    )
    assert read_result.found is True, read_result.error
    assert read_result.content is not None
    assert "OriginalAlpha" in read_result.content


def test_working_tree_drift_does_not_poison_git_read(
    zoekt_client: ZoektClient,
    git_repo_at_revision: tuple[str, str],
) -> None:
    repo_key, revision = git_repo_at_revision
    repo_path = Path(repo_key)
    (repo_path / "main.go").write_text(
        "package main\n\nfunc MutatedBeta() {}\n",
        encoding="utf-8",
    )

    read_result = query_read_chunk(
        ReadChunkRequest(
            repo=repo_key,
            file="main.go",
            start_line=1,
            end_line=10,
            revision=revision,
        )
    )
    assert read_result.found is True, read_result.error
    assert read_result.content is not None
    assert "OriginalAlpha" in read_result.content
    assert "MutatedBeta" not in read_result.content
