"""Tests for MCP Zoekt search tool I/O contract models (H2 scope 35)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from repomagic.mcp.zoekt_contract import (
    ReadChunkRequest,
    ReadChunkResult,
    SearchHit,
    SearchRequest,
    SearchResult,
)
from repomagic.stages.ir import Location


def _control_search_request() -> dict:
    return {
        "repo": "eval/fixtures/same-file-chain",
        "query": "func Entry",
        "limit": 10,
    }


def _control_search_result() -> dict:
    return {
        "found": True,
        "hits": [
            {
                "repo": "eval/fixtures/same-file-chain",
                "location": {
                    "file": "chain.go",
                    "start_line": 6,
                    "end_line": 6,
                    "symbol": "Entry",
                },
                "snippet": "func Entry() {",
                "score": 1.0,
            }
        ],
    }


def _control_read_chunk_request() -> dict:
    return {
        "repo": "eval/fixtures/same-file-chain",
        "file": "chain.go",
        "start_line": 6,
        "context_lines": 3,
    }


def _control_read_chunk_result() -> dict:
    return {
        "found": True,
        "location": {
            "file": "chain.go",
            "start_line": 3,
            "end_line": 9,
        },
        "content": (
            "package samefilechain\n\n"
            "// Entry is the labeled entry point for ctrl-same-file-chain.\n"
            "func Entry() {\n\tMid()\n}\n\n"
            "// Mid is the only intermediate on the control path.\n"
        ),
        "truncated": False,
    }


def _r2_search_request() -> dict:
    return {
        "repo": "eval/fixtures/r2-slice",
        "query": "CreateTask file:internal/rest/",
        "limit": 20,
    }


def _r2_search_result() -> dict:
    return {
        "found": True,
        "hits": [
            {
                "repo": "eval/fixtures/r2-slice",
                "location": {
                    "file": "internal/rest/task_handler.go",
                    "start_line": 36,
                    "end_line": 36,
                    "symbol": "TaskHandler.CreateTask",
                },
                "snippet": (
                    "func (t *TaskHandler) CreateTask(ctx context.Context, "
                    "req CreateTaskRequestObject) (CreateTaskResponseObject, error) {"
                ),
                "score": 0.95,
            }
        ],
    }


def _r2_read_chunk_request() -> dict:
    return {
        "repo": "eval/fixtures/r2-slice",
        "file": "internal/rest/task_handler.go",
        "start_line": 36,
        "end_line": 45,
    }


def _r2_read_chunk_result() -> dict:
    return {
        "found": True,
        "location": {
            "file": "internal/rest/task_handler.go",
            "start_line": 36,
            "end_line": 45,
        },
        "content": (
            "func (t *TaskHandler) CreateTask(ctx context.Context, req CreateTaskRequestObject) "
            "(CreateTaskResponseObject, error) {\n\tvar priority *internal.Priority\n"
        ),
        "truncated": False,
    }


def test_search_request_defaults() -> None:
    req = SearchRequest(
        repo="eval/fixtures/same-file-chain",
        query="func Entry",
    )
    assert req.limit == 50
    assert req.case_sensitive is False


def test_read_chunk_request_defaults() -> None:
    req = ReadChunkRequest(
        repo="eval/fixtures/same-file-chain",
        file="chain.go",
        start_line=6,
    )
    assert req.context_lines == 5
    assert req.max_bytes == 16384
    assert req.end_line is None


def test_control_search_round_trip() -> None:
    req = SearchRequest.model_validate(_control_search_request())
    assert req.query == "func Entry"
    assert req.limit == 10

    result = SearchResult.model_validate(_control_search_result())
    restored = SearchResult.model_validate_json(result.model_dump_json())
    assert restored.found is True
    assert len(restored.hits) == 1
    hit = restored.hits[0]
    assert hit.location.file == "chain.go"
    assert hit.location.start_line == 6
    assert hit.repo == "eval/fixtures/same-file-chain"
    assert hit.snippet == "func Entry() {"
    assert hit.score == 1.0


def test_control_read_chunk_round_trip() -> None:
    req = ReadChunkRequest.model_validate(_control_read_chunk_request())
    assert req.context_lines == 3

    result = ReadChunkResult.model_validate(_control_read_chunk_result())
    restored = ReadChunkResult.model_validate_json(result.model_dump_json())
    assert restored.found is True
    assert restored.location is not None
    assert restored.location.file == "chain.go"
    assert restored.truncated is False
    assert "func Entry()" in (restored.content or "")


def test_r2_search_round_trip() -> None:
    req = SearchRequest.model_validate(_r2_search_request())
    assert "CreateTask" in req.query

    result = SearchResult.model_validate(_r2_search_result())
    restored = SearchResult.model_validate_json(result.model_dump_json())
    hit = restored.hits[0]
    assert hit.repo == "eval/fixtures/r2-slice"
    assert hit.location.file == "internal/rest/task_handler.go"
    assert hit.location.symbol == "TaskHandler.CreateTask"
    assert hit.score == 0.95


def test_r2_read_chunk_round_trip() -> None:
    req = ReadChunkRequest.model_validate(_r2_read_chunk_request())
    assert req.end_line == 45

    result = ReadChunkResult.model_validate(_r2_read_chunk_result())
    restored = ReadChunkResult.model_validate_json(result.model_dump_json())
    assert restored.location is not None
    assert restored.location.start_line == 36


def test_not_found_search() -> None:
    result = SearchResult(found=False)
    payload = result.model_dump(mode="json")
    assert payload["found"] is False
    assert payload["hits"] == []


def test_empty_search_hits() -> None:
    result = SearchResult(found=True, hits=[])
    assert result.hits == []


def test_not_found_read_chunk() -> None:
    result = ReadChunkResult(found=False)
    assert result.location is None
    assert result.content is None


def test_truncated_read_chunk() -> None:
    result = ReadChunkResult(
        found=True,
        location=Location(file="chain.go", start_line=1, end_line=100),
        content="partial content",
        truncated=True,
    )
    assert result.truncated is True


def test_search_hit_without_score() -> None:
    hit = SearchHit(
        repo="eval/fixtures/same-file-chain",
        location=Location(file="chain.go", start_line=6),
        snippet="func Entry() {",
    )
    assert hit.score is None


def test_search_request_rejects_both_repo_and_repos() -> None:
    with pytest.raises(ValidationError):
        SearchRequest.model_validate(
            {
                "repo": "eval/fixtures/same-file-chain",
                "repos": ["eval/fixtures/cross-package-chain"],
                "query": "func Entry",
            }
        )


def test_search_request_rejects_neither_repo_nor_repos() -> None:
    with pytest.raises(ValidationError):
        SearchRequest.model_validate({"query": "func Entry"})


def test_search_request_accepts_repos() -> None:
    req = SearchRequest.model_validate(
        {
            "repos": [
                "eval/fixtures/same-file-chain",
                "eval/fixtures/cross-package-chain",
            ],
            "query": "func Entry",
        }
    )
    assert req.repo is None
    assert req.repos == [
        "eval/fixtures/same-file-chain",
        "eval/fixtures/cross-package-chain",
    ]


def test_search_request_accepts_revision() -> None:
    req = SearchRequest.model_validate(
        {
            "repo": "eval/fixtures/same-file-chain",
            "query": "func Entry",
            "revision": "abc123def456",
        }
    )
    assert req.revision == "abc123def456"


def test_search_hit_includes_revision() -> None:
    hit = SearchHit(
        repo="eval/fixtures/same-file-chain",
        revision="abc123def456",
        location=Location(file="chain.go", start_line=6),
        snippet="func Entry() {",
    )
    assert hit.revision == "abc123def456"


def test_read_chunk_request_accepts_revision() -> None:
    req = ReadChunkRequest.model_validate(
        {
            "repo": "eval/fixtures/same-file-chain",
            "file": "chain.go",
            "start_line": 6,
            "revision": "abc123def456",
        }
    )
    assert req.revision == "abc123def456"


def test_search_request_rejects_empty_repos() -> None:
    with pytest.raises(ValidationError):
        SearchRequest.model_validate({"repos": [], "query": "func Entry"})


def test_search_hit_rejects_structural_smuggling() -> None:
    with pytest.raises(ValidationError):
        SearchHit.model_validate(
            {
                "repo": "eval/fixtures/same-file-chain",
                "location": {"file": "chain.go", "start_line": 6},
                "snippet": "func Entry() {",
                "confidence": "confident",
            }
        )


def test_search_result_rejects_edge_smuggling() -> None:
    with pytest.raises(ValidationError):
        SearchResult.model_validate(
            {
                "found": True,
                "hits": [],
                "edges": [],
            }
        )
