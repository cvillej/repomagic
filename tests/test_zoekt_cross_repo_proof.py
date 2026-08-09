"""Live Zoekt proof for P17 multi-repo search (scope 968)."""

from __future__ import annotations

import shutil
import time
from pathlib import Path

import pytest

from repomagic.config import find_repo_root, load_settings
from repomagic.mcp.zoekt_contract import SearchRequest
from repomagic.zoekt.client import ZoektClient, create_zoekt_client
from repomagic.zoekt.index import index_repo, zoekt_repo_name
from repomagic.zoekt.queries import (
    ERROR_NOT_INDEXED,
    ERROR_REPO_NOT_FOUND,
    query_search,
    repo_is_indexed,
)

FIXTURE_A = "eval/fixtures/same-file-chain"
FIXTURE_B = "eval/fixtures/cross-package-chain"
UNKNOWN_REPO = "eval/fixtures/does-not-exist"


def _wait_indexed(client: ZoektClient, repo_name: str, *, timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if repo_is_indexed(client, repo_name):
            return
        time.sleep(0.5)
    pytest.fail(f"Zoekt did not list indexed repo {repo_name!r} in time")


def _copy_fixture(src_rel: str, dest: Path) -> Path:
    src = find_repo_root() / src_rel
    shutil.copytree(src, dest)
    return dest


@pytest.fixture
def zoekt_client() -> ZoektClient:
    settings = load_settings()
    client = create_zoekt_client(settings=settings)
    if not client.is_available():
        pytest.skip(f"Zoekt not available at {settings.zoekt_url}")
    return client


@pytest.fixture
def indexed_pair(zoekt_client: ZoektClient, tmp_path: Path) -> tuple[str, str]:
    repo_a = _copy_fixture(FIXTURE_A, tmp_path / "repo-a")
    repo_b = _copy_fixture(FIXTURE_B, tmp_path / "repo-b")

    repo_a_key = str(repo_a.resolve())
    repo_b_key = str(repo_b.resolve())
    repo_a_name = zoekt_repo_name(repo_a_key)
    repo_b_name = zoekt_repo_name(repo_b_key)

    first_a = index_repo(repo_a_key)
    first_b = index_repo(repo_b_key)
    assert first_a.skipped is False
    assert first_b.skipped is False

    _wait_indexed(zoekt_client, repo_a_name)
    _wait_indexed(zoekt_client, repo_b_name)

    return repo_a_key, repo_b_key


def test_multi_repo_search_attributes_hits_by_repo(
    zoekt_client: ZoektClient,
    indexed_pair: tuple[str, str],
) -> None:
    repo_a_key, repo_b_key = indexed_pair

    entry_result = query_search(
        zoekt_client,
        SearchRequest(repos=[repo_a_key, repo_b_key], query="func Entry", limit=20),
    )
    assert entry_result.found is True, entry_result.error
    assert entry_result.hits
    assert all(hit.repo == repo_a_key for hit in entry_result.hits)
    assert any("func Entry" in hit.snippet for hit in entry_result.hits)

    insert_result = query_search(
        zoekt_client,
        SearchRequest(repos=[repo_a_key, repo_b_key], query="InsertTask", limit=20),
    )
    assert insert_result.found is True, insert_result.error
    assert insert_result.hits
    assert all(hit.repo == repo_b_key for hit in insert_result.hits)
    assert any("InsertTask" in hit.snippet for hit in insert_result.hits)

    combined_result = query_search(
        zoekt_client,
        SearchRequest(repos=[repo_a_key, repo_b_key], query="chain", limit=50),
    )
    assert combined_result.found is True, combined_result.error
    hit_repos = {hit.repo for hit in combined_result.hits}
    assert repo_a_key in hit_repos
    assert repo_b_key in hit_repos


def test_single_repo_search_unchanged(
    zoekt_client: ZoektClient,
    indexed_pair: tuple[str, str],
) -> None:
    repo_a_key, _repo_b_key = indexed_pair

    result = query_search(
        zoekt_client,
        SearchRequest(repo=repo_a_key, query="func Entry", limit=20),
    )
    assert result.found is True, result.error
    assert result.hits
    assert all(hit.repo == repo_a_key for hit in result.hits)
    assert any("func Entry" in hit.snippet for hit in result.hits)


def test_multi_repo_unknown_member_fails_whole_call(
    zoekt_client: ZoektClient,
    indexed_pair: tuple[str, str],
) -> None:
    repo_a_key, repo_b_key = indexed_pair

    result = query_search(
        zoekt_client,
        SearchRequest(repos=[repo_a_key, UNKNOWN_REPO], query="func Entry"),
    )
    assert result.found is False
    assert result.hits == []
    assert result.error == ERROR_REPO_NOT_FOUND

    # Known repos still searchable alone after the failed multi-repo call.
    solo = query_search(
        zoekt_client,
        SearchRequest(repo=repo_b_key, query="InsertTask", limit=20),
    )
    assert solo.found is True, solo.error
    assert solo.hits


def test_multi_repo_not_indexed_member_fails_whole_call(
    zoekt_client: ZoektClient,
    tmp_path: Path,
) -> None:
    repo_a = _copy_fixture(FIXTURE_A, tmp_path / "repo-a-only")
    repo_b = _copy_fixture(FIXTURE_B, tmp_path / "repo-b-unindexed")

    repo_a_key = str(repo_a.resolve())
    repo_b_key = str(repo_b.resolve())
    repo_a_name = zoekt_repo_name(repo_a_key)

    indexed = index_repo(repo_a_key)
    assert indexed.skipped is False
    _wait_indexed(zoekt_client, repo_a_name)

    result = query_search(
        zoekt_client,
        SearchRequest(repos=[repo_a_key, repo_b_key], query="func Entry"),
    )
    assert result.found is False
    assert result.hits == []
    assert result.error == ERROR_NOT_INDEXED
