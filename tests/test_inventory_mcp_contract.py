"""Tests for MCP inventory tool I/O contract models (H2 scope 34)."""

from __future__ import annotations

from repomagic.mcp.inventory_contract import (
    FileEntry,
    FindSymbolRequest,
    FindSymbolResult,
    GeneratedField,
    GeneratedProvenance,
    IndexStatus,
    LanguageCount,
    ListFilesRequest,
    ListFilesResult,
    RepoInfoRequest,
    RepoInfoResult,
    SymbolMatch,
)
from repomagic.stages.ir import Location, SymbolKind


def _control_repo_info_request() -> dict:
    return {"repo": "eval/fixtures/same-file-chain"}


def _control_repo_info_result() -> dict:
    return {
        "found": True,
        "local_path": "/Users/dev/repomagic/eval/fixtures/same-file-chain",
        "remote_url": None,
        "last_indexed_at": "2026-08-08T10:00:00Z",
        "index_status": "succeeded",
        "file_count": 1,
        "languages": [{"language": "go", "file_count": 1}],
    }


def _control_list_files_request() -> dict:
    return {
        "repo": "eval/fixtures/same-file-chain",
        "path_prefix": "",
        "limit": 50,
    }


def _control_list_files_result() -> dict:
    return {
        "found": True,
        "files": [
            {
                "path": "chain.go",
                "language": "go",
                "size_bytes": 512,
            }
        ],
    }


def _control_find_symbol_request() -> dict:
    return {
        "repo": "eval/fixtures/same-file-chain",
        "name": "Entry",
        "kinds": ["func"],
        "limit": 10,
    }


def _control_find_symbol_result() -> dict:
    return {
        "found": True,
        "matches": [
            {
                "location": {
                    "file": "chain.go",
                    "start_line": 6,
                    "end_line": 8,
                    "symbol": "Entry",
                },
                "name": "Entry",
                "kind": "func",
                "qualified_name": "samefilechain.Entry",
                "package_path": "samefilechain",
            }
        ],
    }


def _r2_repo_info_result() -> dict:
    return {
        "found": True,
        "local_path": "/Users/dev/repomagic/eval/fixtures/r2-slice",
        "remote_url": "github.com/MarioCarrion/todo-api-microservice-example",
        "last_indexed_at": "2026-08-08T11:00:00Z",
        "index_status": "succeeded",
        "file_count": 128,
        "languages": [
            {"language": "go", "file_count": 120},
            {"language": "sql", "file_count": 8},
        ],
        "summary": {
            "text": "Todo API microservice with REST handlers and PostgreSQL persistence.",
            "provenance": "generated",
        },
    }


def _r2_find_symbol_result() -> dict:
    return {
        "found": True,
        "matches": [
            {
                "location": {
                    "file": "internal/rest/task_handler.go",
                    "start_line": 36,
                    "end_line": 82,
                    "symbol": "TaskHandler.CreateTask",
                },
                "name": "CreateTask",
                "kind": "method",
                "qualified_name": "rest.TaskHandler.CreateTask",
                "package_path": "github.com/MarioCarrion/todo-api-microservice-example/internal/rest",
            }
        ],
    }


def test_repo_info_request_defaults() -> None:
    req = RepoInfoRequest(repo="eval/fixtures/same-file-chain")
    assert req.repo == "eval/fixtures/same-file-chain"


def test_list_files_request_defaults() -> None:
    req = ListFilesRequest(
        repo="eval/fixtures/same-file-chain",
        path_prefix="internal/rest/",
    )
    assert req.limit == 200


def test_find_symbol_request_defaults() -> None:
    req = FindSymbolRequest(
        repo="eval/fixtures/r2-slice",
        name="CreateTask",
    )
    assert req.kinds is None
    assert req.limit == 50


def test_control_repo_info_round_trip() -> None:
    payload = _control_repo_info_result()
    result = RepoInfoResult.model_validate(payload)
    restored = RepoInfoResult.model_validate_json(result.model_dump_json())
    assert restored.found is True
    assert restored.file_count == 1
    assert len(restored.languages) == 1
    assert restored.languages[0].language == "go"
    assert restored.index_status == IndexStatus.SUCCEEDED
    assert restored.summary is None


def test_control_repo_info_request_round_trip() -> None:
    payload = _control_repo_info_request()
    req = RepoInfoRequest.model_validate(payload)
    restored = RepoInfoRequest.model_validate_json(req.model_dump_json())
    assert restored.repo == payload["repo"]


def test_control_list_files_round_trip() -> None:
    req = ListFilesRequest.model_validate(_control_list_files_request())
    assert req.path_prefix == ""
    assert req.limit == 50

    result = ListFilesResult.model_validate(_control_list_files_result())
    restored = ListFilesResult.model_validate_json(result.model_dump_json())
    assert restored.found is True
    assert len(restored.files) == 1
    assert restored.files[0].path == "chain.go"
    assert restored.files[0].size_bytes == 512


def test_control_find_symbol_round_trip() -> None:
    req = FindSymbolRequest.model_validate(_control_find_symbol_request())
    assert req.kinds == [SymbolKind.FUNC]

    result = FindSymbolResult.model_validate(_control_find_symbol_result())
    restored = FindSymbolResult.model_validate_json(result.model_dump_json())
    assert len(restored.matches) == 1
    assert restored.matches[0].name == "Entry"
    assert restored.matches[0].kind == SymbolKind.FUNC
    assert restored.matches[0].location.file == "chain.go"


def test_r2_repo_info_with_generated_summary() -> None:
    result = RepoInfoResult.model_validate(_r2_repo_info_result())
    assert result.summary is not None
    assert result.summary.provenance == GeneratedProvenance.GENERATED
    assert "Todo API" in result.summary.text
    assert result.file_count == 128
    assert len(result.languages) == 2


def test_r2_find_symbol_round_trip() -> None:
    result = FindSymbolResult.model_validate(_r2_find_symbol_result())
    restored = FindSymbolResult.model_validate_json(result.model_dump_json())
    match = restored.matches[0]
    assert match.name == "CreateTask"
    assert match.kind == SymbolKind.METHOD
    assert match.location.file == "internal/rest/task_handler.go"
    assert match.qualified_name == "rest.TaskHandler.CreateTask"


def test_not_found_repo_info() -> None:
    result = RepoInfoResult(found=False)
    payload = result.model_dump(mode="json")
    assert payload["found"] is False
    assert payload["local_path"] is None
    assert payload["languages"] == []


def test_not_found_list_files() -> None:
    result = ListFilesResult(found=False)
    assert result.files == []


def test_empty_find_symbol_matches() -> None:
    result = FindSymbolResult(found=True, matches=[])
    assert result.matches == []


def test_generated_field_model() -> None:
    field = GeneratedField(text="summary text")
    assert field.provenance == GeneratedProvenance.GENERATED
    payload = field.model_dump(mode="json")
    assert payload["provenance"] == "generated"


def test_symbol_match_location_fields() -> None:
    match = SymbolMatch(
        location=Location(file="chain.go", start_line=6, end_line=8, symbol="Entry"),
        name="Entry",
        kind=SymbolKind.FUNC,
    )
    payload = match.model_dump(mode="json")
    assert payload["location"]["start_line"] == 6


def test_file_entry_model() -> None:
    entry = FileEntry(path="chain.go", language="go", size_bytes=512)
    assert entry.path == "chain.go"


def test_language_count_model() -> None:
    count = LanguageCount(language="go", file_count=42)
    assert count.file_count == 42
