"""Live Zoekt proof for P16 cheap reindex (scope 847)."""

from __future__ import annotations

import shutil
import time
from pathlib import Path

import pytest

from repomagic.config import find_repo_root, load_settings
from repomagic.mcp.zoekt_contract import SearchRequest
from repomagic.zoekt.client import ZoektClient, create_zoekt_client
from repomagic.zoekt.index import index_repo, zoekt_repo_name
from repomagic.zoekt.queries import query_search, repo_is_indexed

FIXTURE_A = "eval/fixtures/same-file-chain"
FIXTURE_B = "eval/fixtures/cross-package-chain"
MARKER_V1 = "P16IncrMarkerV1"
MARKER_V2 = "P16IncrMarkerV2"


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


def _search_hits(client: ZoektClient, repo_key: str, query: str) -> list[str]:
    result = query_search(
        client,
        SearchRequest(repo=repo_key, query=query, limit=20),
    )
    assert result.found is True, result.error
    return [hit.snippet for hit in result.hits]


@pytest.fixture
def zoekt_client() -> ZoektClient:
    settings = load_settings()
    client = create_zoekt_client(settings=settings)
    if not client.is_available():
        pytest.skip(f"Zoekt not available at {settings.zoekt_url}")
    return client


def test_cheap_reindex_updates_a_without_rebuilding_b(
    zoekt_client: ZoektClient,
    tmp_path: Path,
) -> None:
    repo_a = _copy_fixture(FIXTURE_A, tmp_path / "repo-a")
    repo_b = _copy_fixture(FIXTURE_B, tmp_path / "repo-b")

    chain_go = repo_a / "chain.go"
    original = chain_go.read_text(encoding="utf-8")
    chain_go.write_text(f"// {MARKER_V1}\n{original}", encoding="utf-8")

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

    a_entry_hits = _search_hits(zoekt_client, repo_a_key, "func Entry")
    assert any("func Entry" in snippet for snippet in a_entry_hits)
    b_insert_hits = _search_hits(zoekt_client, repo_b_key, "InsertTask")
    assert any("InsertTask" in snippet for snippet in b_insert_hits)
    assert any(MARKER_V1 in snippet for snippet in _search_hits(zoekt_client, repo_a_key, MARKER_V1))

    mutated = chain_go.read_text(encoding="utf-8").replace(MARKER_V1, MARKER_V2)
    chain_go.write_text(mutated, encoding="utf-8")

    reindex_a = index_repo(repo_a_key)
    assert reindex_a.skipped is False

    _wait_indexed(zoekt_client, repo_a_name)
    assert any(MARKER_V2 in snippet for snippet in _search_hits(zoekt_client, repo_a_key, MARKER_V2))
    v1_result = query_search(
        zoekt_client,
        SearchRequest(repo=repo_a_key, query=MARKER_V1, limit=20),
    )
    assert v1_result.found is True
    assert v1_result.hits == []

    assert repo_is_indexed(zoekt_client, repo_b_name)
    b_after = _search_hits(zoekt_client, repo_b_key, "InsertTask")
    assert any("InsertTask" in snippet for snippet in b_after)

    skip_a = index_repo(repo_a_key)
    assert skip_a.skipped is True
    assert repo_is_indexed(zoekt_client, repo_b_name)
    b_stable = _search_hits(zoekt_client, repo_b_key, "InsertTask")
    assert any("InsertTask" in snippet for snippet in b_stable)
