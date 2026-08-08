"""MCP stdio server exposing v0 structure tools — docs/MCP_TOOL_CONTRACT.md."""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer

from repomagic.graph.db import neo4j_session
from repomagic.inventory.db import inventory_session_scope
from repomagic.mcp.contract import (
    CalleesRequest,
    CallersRequest,
    PathRequest,
    SymbolRef,
)
from repomagic.query.context import RepoContextError
from repomagic.query.errors import SymbolRefError
from repomagic.query.store import query_callees_store, query_callers_store, query_path_store
from repomagic.stages.ir import Confidence

mcp = MCPServer("repomagic")


def _symbol_ref_from_dict(payload: dict[str, Any]) -> SymbolRef:
    return SymbolRef.model_validate(payload)


def _run_structure_query(handler, request, *, neo4j=None, pg_session=None):
    if neo4j is not None and pg_session is not None:
        return handler(neo4j, pg_session, request)
    with inventory_session_scope() as pg_session:
        with neo4j_session() as neo4j:
            return handler(neo4j, pg_session, request)


def handle_path(
    repo: str,
    entry: dict[str, Any],
    toward: list[str] | None = None,
    include_hypotheses: bool = False,
    max_hops: int = 32,
    max_paths: int = 10,
    *,
    _neo4j_session=None,
    _pg_session=None,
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
    result = _run_structure_query(
        query_path_store,
        request,
        neo4j=_neo4j_session,
        pg_session=_pg_session,
    )
    return result.model_dump(mode="json", by_alias=True)


def handle_callers(
    repo: str,
    symbol: dict[str, Any],
    min_confidence: str = "confident",
    limit: int = 50,
    *,
    _neo4j_session=None,
    _pg_session=None,
) -> dict[str, Any]:
    """Run the callers query handler."""
    request = CallersRequest(
        repo=repo,
        symbol=_symbol_ref_from_dict(symbol),
        min_confidence=Confidence(min_confidence),
        limit=limit,
    )
    result = _run_structure_query(
        query_callers_store,
        request,
        neo4j=_neo4j_session,
        pg_session=_pg_session,
    )
    return result.model_dump(mode="json", by_alias=True)


def handle_callees(
    repo: str,
    symbol: dict[str, Any],
    min_confidence: str = "confident",
    limit: int = 50,
    *,
    _neo4j_session=None,
    _pg_session=None,
) -> dict[str, Any]:
    """Run the callees query handler."""
    request = CalleesRequest(
        repo=repo,
        symbol=_symbol_ref_from_dict(symbol),
        min_confidence=Confidence(min_confidence),
        limit=limit,
    )
    result = _run_structure_query(
        query_callees_store,
        request,
        neo4j=_neo4j_session,
        pg_session=_pg_session,
    )
    return result.model_dump(mode="json", by_alias=True)


def _structure_tool_error_payload(exc: Exception, *, edges_key: str) -> dict[str, Any]:
    if isinstance(exc, SymbolRefError):
        empty: dict[str, Any] = {"paths": [], "unresolved": []} if edges_key == "paths" else {
            "edges": [],
            "unresolved": [],
        }
        empty["error"] = str(exc)
        return empty
    if isinstance(exc, (FileNotFoundError, RepoContextError)):
        empty = {"paths": [], "unresolved": []} if edges_key == "paths" else {
            "edges": [],
            "unresolved": [],
        }
        empty["error"] = str(exc)
        return empty
    raise exc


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
    except (SymbolRefError, FileNotFoundError, RepoContextError) as exc:
        return _structure_tool_error_payload(exc, edges_key="paths")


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
    except (SymbolRefError, FileNotFoundError, RepoContextError) as exc:
        return _structure_tool_error_payload(exc, edges_key="edges")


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
    except (SymbolRefError, FileNotFoundError, RepoContextError) as exc:
        return _structure_tool_error_payload(exc, edges_key="edges")


def main() -> None:
    """Entry point for repomagic-mcp stdio server."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
