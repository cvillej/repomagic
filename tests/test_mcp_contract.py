"""Tests for MCP tool I/O contract models (P3 scope 16)."""

from __future__ import annotations

from repomagic.mcp.contract import (
    CalleesRequest,
    CallersRequest,
    EdgesResult,
    PathItem,
    PathRequest,
    PathResult,
    SinkLabel,
    SymbolRef,
    UnresolvedItem,
)
from repomagic.stages.ir import Confidence, Location, ResolutionMethod, SinkKind
from repomagic.stages.mcpmap import Edge


def _control_path_request() -> dict:
    return {
        "repo": "eval/fixtures/same-file-chain",
        "entry": {
            "location": {"file": "chain.go", "start_line": 6, "symbol": "Entry"},
        },
        "toward": ["db"],
        "include_hypotheses": False,
        "max_hops": 8,
        "max_paths": 5,
    }


def _control_path_result() -> dict:
    return {
        "paths": [
            {
                "hops": [
                    {
                        "from": {"file": "chain.go", "start_line": 6, "symbol": "Entry"},
                        "to": {"file": "chain.go", "start_line": 11, "symbol": "Mid"},
                        "confidence": "confident",
                        "method": "same_file_ast",
                        "call_site": {"file": "chain.go", "start_line": 7},
                    },
                    {
                        "from": {"file": "chain.go", "start_line": 11, "symbol": "Mid"},
                        "to": {"file": "chain.go", "start_line": 16, "symbol": "SinkDB"},
                        "confidence": "confident",
                        "method": "same_file_ast",
                        "call_site": {"file": "chain.go", "start_line": 12},
                    },
                ],
                "sink": {
                    "kind": "db",
                    "location": {
                        "file": "chain.go",
                        "start_line": 16,
                        "symbol": "SinkDB",
                    },
                },
            }
        ],
        "unresolved": [],
    }


def _control_callers_request() -> dict:
    return {
        "repo": "eval/fixtures/same-file-chain",
        "symbol": {
            "location": {"file": "chain.go", "start_line": 11, "symbol": "Mid"},
        },
        "min_confidence": "confident",
        "limit": 10,
    }


def _control_callers_result() -> dict:
    return {
        "edges": [
            {
                "from": {"file": "chain.go", "start_line": 6, "symbol": "Entry"},
                "to": {"file": "chain.go", "start_line": 11, "symbol": "Mid"},
                "confidence": "confident",
                "method": "same_file_ast",
                "call_site": {"file": "chain.go", "start_line": 7},
            }
        ],
        "unresolved": [],
    }


def _r2_path_result_unresolved() -> dict:
    return {
        "paths": [
            {
                "hops": [
                    {
                        "from": {
                            "file": "internal/rest/task_handler.go",
                            "start_line": 36,
                            "symbol": "TaskHandler.CreateTask",
                        },
                        "to": {
                            "file": "internal/service/task.go",
                            "start_line": 20,
                            "symbol": "Task.Create",
                        },
                        "confidence": "confident",
                        "method": "import_resolved",
                        "call_site": {
                            "file": "internal/rest/task_handler.go",
                            "start_line": 58,
                        },
                    }
                ],
                "sink": {
                    "kind": "db",
                    "location": {
                        "file": "internal/postgresql/db/tasks.sql.go",
                        "start_line": 42,
                        "symbol": "Queries.InsertTask",
                    },
                },
            }
        ],
        "unresolved": [
            {
                "call_site": {
                    "file": "internal/rest/task_handler.go",
                    "start_line": 72,
                },
                "reason": "interface_field_call",
                "method": "unresolved",
                "note": "TaskService interface; concrete type wired in cmd/rest-server",
            }
        ],
    }


def test_path_request_defaults() -> None:
    req = PathRequest(
        repo="eval/fixtures/same-file-chain",
        entry=SymbolRef(location=Location(file="chain.go", start_line=6, symbol="Entry")),
    )
    assert req.include_hypotheses is False
    assert req.max_hops == 32
    assert req.max_paths == 10
    assert req.toward is None


def test_callers_request_defaults() -> None:
    req = CallersRequest(
        repo="eval/fixtures/same-file-chain",
        symbol=SymbolRef(location=Location(file="chain.go", start_line=11, symbol="Mid")),
    )
    assert req.min_confidence == Confidence.CONFIDENT
    assert req.limit == 50


def test_callees_request_defaults() -> None:
    req = CalleesRequest(
        repo="eval/fixtures/same-file-chain",
        symbol=SymbolRef(location=Location(file="chain.go", start_line=11, symbol="Mid")),
    )
    assert req.min_confidence == Confidence.CONFIDENT
    assert req.limit == 50


def test_control_path_request_round_trip() -> None:
    payload = _control_path_request()
    req = PathRequest.model_validate(payload)
    restored = PathRequest.model_validate_json(req.model_dump_json())
    assert restored.repo == payload["repo"]
    assert restored.entry.location is not None
    assert restored.entry.location.symbol == "Entry"
    assert restored.include_hypotheses is False
    assert restored.toward == ["db"]


def test_control_path_result_round_trip() -> None:
    payload = _control_path_result()
    result = PathResult.model_validate(payload)
    restored = PathResult.model_validate_json(result.model_dump_json())
    assert len(restored.paths) == 1
    assert len(restored.paths[0].hops) == 2
    assert restored.paths[0].sink is not None
    assert restored.paths[0].sink.kind == SinkKind.DB
    assert restored.paths[0].hops[0].confidence == Confidence.CONFIDENT
    assert restored.paths[0].hops[0].method == ResolutionMethod.SAME_FILE_AST
    assert restored.unresolved == []


def test_control_callers_round_trip() -> None:
    req = CallersRequest.model_validate(_control_callers_request())
    assert req.min_confidence == Confidence.CONFIDENT

    result = EdgesResult.model_validate(_control_callers_result())
    restored = EdgesResult.model_validate_json(result.model_dump_json())
    assert len(restored.edges) == 1
    assert restored.edges[0].from_.symbol == "Entry"
    assert restored.edges[0].to.symbol == "Mid"


def test_callees_result_round_trip() -> None:
    payload = {
        "edges": [
            {
                "from": {"file": "chain.go", "start_line": 11, "symbol": "Mid"},
                "to": {"file": "chain.go", "start_line": 16, "symbol": "SinkDB"},
                "confidence": "confident",
                "method": "same_file_ast",
                "call_site": {"file": "chain.go", "start_line": 12},
            }
        ],
        "unresolved": [],
    }
    result = EdgesResult.model_validate(payload)
    assert result.edges[0].from_.symbol == "Mid"
    assert result.edges[0].to.symbol == "SinkDB"


def test_r2_path_result_with_unresolved() -> None:
    result = PathResult.model_validate(_r2_path_result_unresolved())
    assert len(result.paths) == 1
    assert result.paths[0].hops[0].method == ResolutionMethod.IMPORT_RESOLVED
    assert len(result.unresolved) == 1
    assert result.unresolved[0].reason == "interface_field_call"
    assert result.unresolved[0].method == ResolutionMethod.UNRESOLVED
    assert result.unresolved[0].note is not None


def test_edge_serializes_from_alias() -> None:
    item = PathItem(
        hops=[
            Edge(
                from_=Location(file="chain.go", start_line=6, symbol="Entry"),
                to=Location(file="chain.go", start_line=11, symbol="Mid"),
                confidence=Confidence.CONFIDENT,
                method=ResolutionMethod.SAME_FILE_AST,
            )
        ]
    )
    payload = item.model_dump(mode="json", by_alias=True)
    assert payload["hops"][0]["from"]["symbol"] == "Entry"
    assert "from_" not in payload["hops"][0]


def test_unresolved_item_defaults() -> None:
    item = UnresolvedItem(
        call_site=Location(file="chain.go", start_line=7),
        reason="interface_call",
    )
    assert item.method == ResolutionMethod.UNRESOLVED
    assert item.note is None
