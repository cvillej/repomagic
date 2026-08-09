"""Integration tests for Zoekt-backed MCP search tools (P5 scope 43)."""

from __future__ import annotations

import time

import pytest

from repomagic.config import load_settings
from repomagic.mcp.server import handle_read_chunk, handle_search
from repomagic.mcp.zoekt_contract import ReadChunkRequest, SearchRequest
from repomagic.zoekt.client import ZoektClient, create_zoekt_client
from repomagic.zoekt.index import index_repo, zoekt_repo_name
from repomagic.zoekt.queries import (
    ERROR_FILE_NOT_FOUND,
    ERROR_NOT_INDEXED,
    ERROR_REPO_NOT_FOUND,
    ERROR_ZOEKT_UNAVAILABLE,
    query_read_chunk,
    query_search,
    repo_is_indexed,
)

CONTROL_REPO = "eval/fixtures/same-file-chain"
SECOND_REPO = "eval/fixtures/cross-package-chain"
UNKNOWN_REPO = "eval/fixtures/does-not-exist"


class _MockZoektClient:
    """Minimal Zoekt client stub for multi-repo unit tests."""

    def __init__(
        self,
        *,
        indexed: set[str],
        search_response: dict[str, object] | None = None,
        available: bool = True,
    ) -> None:
        self._indexed = indexed
        self._search_response = search_response or {"Result": {"Files": []}}
        self._available = available
        self.last_search_query: str | None = None

    def is_available(self) -> bool:
        return self._available

    def list_repos(self, query: str) -> dict[str, object]:
        prefix = "repo:"
        suffix = "$"
        if not (query.startswith(prefix) and query.endswith(suffix)):
            return {"List": {"Repos": []}}
        repo_name = query[len(prefix) : -len(suffix)]
        if repo_name not in self._indexed:
            return {"List": {"Repos": []}}
        return {
            "List": {
                "Repos": [{"Repository": {"Name": repo_name}}],
            },
        }

    def search(self, query: str, opts: dict[str, object] | None = None) -> dict[str, object]:
        _ = opts
        self.last_search_query = query
        return self._search_response


@pytest.fixture(scope="session")
def zoekt_client() -> ZoektClient:
    settings = load_settings()
    client = create_zoekt_client(settings=settings)
    if not client.is_available():
        pytest.skip(f"Zoekt not available at {settings.zoekt_url}")
    return client


@pytest.fixture(scope="session")
def indexed_same_file_chain(zoekt_client: ZoektClient) -> str:
    repo_name = index_repo(CONTROL_REPO).repo_name
    deadline = time.time() + 30.0
    while time.time() < deadline:
        if repo_is_indexed(zoekt_client, repo_name):
            return repo_name
        time.sleep(0.5)
    pytest.fail(f"Zoekt did not list indexed repo {repo_name!r} in time")


def test_build_zoekt_query_includes_repo_filter() -> None:
    from repomagic.zoekt.queries import build_zoekt_query

    request = SearchRequest(repo=CONTROL_REPO, query="func Entry", limit=10)
    zoekt_query = build_zoekt_query(request, [zoekt_repo_name(CONTROL_REPO)])
    assert "repo:eval/fixtures/same-file-chain$" in zoekt_query
    assert 'content:"func Entry"' in zoekt_query


def test_build_zoekt_query_multi_repo_or_filter() -> None:
    from repomagic.zoekt.queries import build_zoekt_query

    request = SearchRequest(
        repos=[CONTROL_REPO, SECOND_REPO],
        query="func Entry",
        limit=10,
    )
    zoekt_query = build_zoekt_query(
        request,
        [
            zoekt_repo_name(CONTROL_REPO),
            zoekt_repo_name(SECOND_REPO),
        ],
    )
    assert (
        "(repo:eval/fixtures/same-file-chain$ or repo:eval/fixtures/cross-package-chain$)"
        in zoekt_query
    )


def test_build_zoekt_query_includes_branch_filter_for_revision() -> None:
    from repomagic.zoekt.queries import build_zoekt_query

    revision = "abc123def4567890abcdef1234567890abcdef12"
    request = SearchRequest(
        repo=CONTROL_REPO,
        query="func Entry",
        revision=revision,
        limit=10,
    )
    zoekt_query = build_zoekt_query(
        request,
        [zoekt_repo_name(CONTROL_REPO)],
        revision=revision,
    )
    assert f"branch:{revision}" in zoekt_query


def test_search_multi_repo_maps_repository_to_hit_repo() -> None:
    repo_a = zoekt_repo_name(CONTROL_REPO)
    repo_b = zoekt_repo_name(SECOND_REPO)
    client = _MockZoektClient(
        indexed={repo_a, repo_b},
        search_response={
            "Result": {
                "Files": [
                    {
                        "Repository": {"Name": repo_a},
                        "FileName": "chain.go",
                        "LineMatches": [{"LineNumber": 6, "Line": "func Entry()"}],
                    },
                    {
                        "Repository": repo_b,
                        "FileName": "chain.go",
                        "LineMatches": [{"LineNumber": 3, "Line": "package chain"}],
                    },
                ],
            },
        },
    )
    result = query_search(
        client,
        SearchRequest(repos=[CONTROL_REPO, SECOND_REPO], query="chain", limit=10),
    )
    assert result.found is True
    assert {hit.repo for hit in result.hits} == {CONTROL_REPO, SECOND_REPO}
    assert client.last_search_query is not None
    assert "(repo:" in client.last_search_query


def test_search_multi_repo_unknown_member() -> None:
    client = _MockZoektClient(indexed=set())
    result = query_search(
        client,
        SearchRequest(repos=[CONTROL_REPO, UNKNOWN_REPO], query="func Entry"),
    )
    assert result.found is False
    assert result.error == ERROR_REPO_NOT_FOUND


def test_search_multi_repo_not_indexed_member() -> None:
    repo_a = zoekt_repo_name(CONTROL_REPO)
    client = _MockZoektClient(indexed={repo_a})
    result = query_search(
        client,
        SearchRequest(repos=[CONTROL_REPO, SECOND_REPO], query="func Entry"),
    )
    assert result.found is False
    assert result.error == ERROR_NOT_INDEXED


def test_handle_search_accepts_repos_without_live_index() -> None:
    repo_a = zoekt_repo_name(CONTROL_REPO)
    client = _MockZoektClient(
        indexed={repo_a},
        search_response={"Result": {"Files": []}},
    )
    payload = handle_search(
        repos=[CONTROL_REPO],
        query="func Entry",
        limit=10,
        _zoekt_client=client,
    )
    assert payload["found"] is True
    assert payload["hits"] == []


def test_search_unknown_repo(
    zoekt_client: ZoektClient,
    indexed_same_file_chain: str,
) -> None:
    _ = indexed_same_file_chain
    result = query_search(
        zoekt_client,
        SearchRequest(repo=UNKNOWN_REPO, query="func Entry"),
    )
    assert result.found is False
    assert result.hits == []
    assert result.error == ERROR_REPO_NOT_FOUND


def test_search_zoekt_unavailable_error() -> None:
    client = ZoektClient("http://127.0.0.1:1")
    result = query_search(
        client,
        SearchRequest(repo=CONTROL_REPO, query="func Entry"),
    )
    assert result.found is False
    assert result.error == ERROR_ZOEKT_UNAVAILABLE


def test_search_not_indexed_error(zoekt_client: ZoektClient) -> None:
    # Checkout exists but was never indexed into this Zoekt instance.
    unindexed = "eval/fixtures/r1-fastapi-slice"
    repo_name = zoekt_repo_name(unindexed)
    if repo_is_indexed(zoekt_client, repo_name):
        pytest.skip(f"{unindexed} already indexed in shared Zoekt")
    result = query_search(
        zoekt_client,
        SearchRequest(repo=unindexed, query="def "),
    )
    assert result.found is False
    assert result.error == ERROR_NOT_INDEXED


def test_search_empty_hits(
    zoekt_client: ZoektClient,
    indexed_same_file_chain: str,
) -> None:
    _ = indexed_same_file_chain
    result = query_search(
        zoekt_client,
        SearchRequest(
            repo=CONTROL_REPO,
            query="this-string-should-not-exist-in-fixture",
        ),
    )
    assert result.found is True
    assert result.hits == []
    assert result.error is None


def test_search_same_file_chain_contract(
    zoekt_client: ZoektClient,
    indexed_same_file_chain: str,
) -> None:
    _ = indexed_same_file_chain
    result = query_search(
        zoekt_client,
        SearchRequest(repo=CONTROL_REPO, query="func Entry", limit=10),
    )
    assert result.found is True
    assert len(result.hits) >= 1
    hit = result.hits[0]
    assert hit.location.file == "chain.go"
    assert hit.location.start_line == 6
    assert "func Entry" in hit.snippet


def test_read_chunk_same_file_chain_contract(
    zoekt_client: ZoektClient,
    indexed_same_file_chain: str,
) -> None:
    _ = indexed_same_file_chain
    result = query_read_chunk(
        ReadChunkRequest(
            repo=CONTROL_REPO,
            file="chain.go",
            start_line=6,
            context_lines=3,
        )
    )
    assert result.found is True
    assert result.location is not None
    assert result.location.file == "chain.go"
    assert result.location.start_line == 3
    assert result.location.end_line == 9
    assert result.truncated is False
    assert "func Entry()" in (result.content or "")


def test_read_chunk_unknown_repo(
    zoekt_client: ZoektClient,
    indexed_same_file_chain: str,
) -> None:
    _ = indexed_same_file_chain
    result = query_read_chunk(
        ReadChunkRequest(
            repo=UNKNOWN_REPO,
            file="chain.go",
            start_line=1,
        )
    )
    assert result.found is False
    assert result.error == ERROR_REPO_NOT_FOUND


def test_read_chunk_missing_file(
    zoekt_client: ZoektClient,
    indexed_same_file_chain: str,
) -> None:
    _ = indexed_same_file_chain
    result = query_read_chunk(
        ReadChunkRequest(
            repo=CONTROL_REPO,
            file="does-not-exist.go",
            start_line=1,
        )
    )
    assert result.found is False
    assert result.error == ERROR_FILE_NOT_FOUND


def test_handlers_use_injected_client(
    zoekt_client: ZoektClient,
    indexed_same_file_chain: str,
) -> None:
    _ = indexed_same_file_chain
    search_payload = handle_search(
        repo=CONTROL_REPO,
        query="func Entry",
        limit=10,
        _zoekt_client=zoekt_client,
    )
    assert search_payload["found"] is True
    assert search_payload["hits"][0]["location"]["file"] == "chain.go"

    read_payload = handle_read_chunk(
        repo=CONTROL_REPO,
        file="chain.go",
        start_line=6,
        context_lines=3,
        _zoekt_client=zoekt_client,
    )
    assert read_payload["found"] is True
    assert read_payload["location"]["start_line"] == 3
