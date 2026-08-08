"""MCP stdio server exposing v0 structure tools — docs/MCP_TOOL_CONTRACT.md."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from mcp.server.mcpserver import MCPServer

from repomagic.mcp.contract import (
    CalleesRequest,
    CallersRequest,
    PathRequest,
    SymbolRef,
)
from repomagic.query import (
    SymbolRefError,
    load_graph_index,
    query_callees,
    query_callers,
    query_path,
)
from repomagic.stages.ir import Confidence

mcp = MCPServer("repomagic")


@lru_cache(maxsize=8)
def _cached_index(repo: str):
    return load_graph_index(repo)


def _symbol_ref_from_dict(payload: dict[str, Any]) -> SymbolRef:
    return SymbolRef.model_validate(payload)


def handle_path(
    repo: str,
    entry: dict[str, Any],
    toward: list[str] | None = None,
    include_hypotheses: bool = False,
    max_hops: int = 32,
    max_paths: int = 10,
) -> dict[str, Any]:
    """Run the path query handler (also used by tests without MCP transport)."""
    request = PathRequest(
        repo=repo,
        entry=_symbol_ref_from_dict(entry),
        toward=toward,
        include_hypotheses=include_hypotheses,
        max_hops=max_hops,
        max_paths=max_paths,
    )
    index = _cached_index(repo)
    result = query_path(index, request)
    return result.model_dump(mode="json", by_alias=True)


def handle_callers(
    repo: str,
    symbol: dict[str, Any],
    min_confidence: str = "confident",
    limit: int = 50,
) -> dict[str, Any]:
    """Run the callers query handler."""
    request = CallersRequest(
        repo=repo,
        symbol=_symbol_ref_from_dict(symbol),
        min_confidence=Confidence(min_confidence),
        limit=limit,
    )
    index = _cached_index(repo)
    result = query_callers(index, request)
    return result.model_dump(mode="json", by_alias=True)


def handle_callees(
    repo: str,
    symbol: dict[str, Any],
    min_confidence: str = "confident",
    limit: int = 50,
) -> dict[str, Any]:
    """Run the callees query handler."""
    request = CalleesRequest(
        repo=repo,
        symbol=_symbol_ref_from_dict(symbol),
        min_confidence=Confidence(min_confidence),
        limit=limit,
    )
    index = _cached_index(repo)
    result = query_callees(index, request)
    return result.model_dump(mode="json", by_alias=True)


@mcp.tool()
def path(
    repo: str,
    entry: dict[str, Any],
    toward: list[str] | None = None,
    include_hypotheses: bool = False,
    max_hops: int = 32,
    max_paths: int = 10,
) -> dict[str, Any]:
    """Trace from an entry point toward labeled sinks with confidence labels."""
    try:
        return handle_path(
            repo=repo,
            entry=entry,
            toward=toward,
            include_hypotheses=include_hypotheses,
            max_hops=max_hops,
            max_paths=max_paths,
        )
    except (SymbolRefError, FileNotFoundError) as exc:
        return {"paths": [], "unresolved": [], "error": str(exc)}


@mcp.tool()
def callers(
    repo: str,
    symbol: dict[str, Any],
    min_confidence: str = "confident",
    limit: int = 50,
) -> dict[str, Any]:
    """List structural callers of a symbol, filterable by min confidence."""
    try:
        return handle_callers(
            repo=repo,
            symbol=symbol,
            min_confidence=min_confidence,
            limit=limit,
        )
    except (SymbolRefError, FileNotFoundError) as exc:
        return {"edges": [], "unresolved": [], "error": str(exc)}


@mcp.tool()
def callees(
    repo: str,
    symbol: dict[str, Any],
    min_confidence: str = "confident",
    limit: int = 50,
) -> dict[str, Any]:
    """List structural callees of a symbol, filterable by min confidence."""
    try:
        return handle_callees(
            repo=repo,
            symbol=symbol,
            min_confidence=min_confidence,
            limit=limit,
        )
    except (SymbolRefError, FileNotFoundError) as exc:
        return {"edges": [], "unresolved": [], "error": str(exc)}


def main() -> None:
    """Entry point for repomagic-mcp stdio server."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
