"""Callers and callees neighborhood queries."""

from __future__ import annotations

from repomagic.mcp.contract import CalleesRequest, CallersRequest, EdgesResult
from repomagic.query.graph import GraphIndex
from repomagic.query.symbols import resolve_symbol_ref
from repomagic.stages.ir import Confidence, ResolvedEdge
from repomagic.stages.mcpmap import to_mcp_edge


def _edge_meets_min_confidence(edge: ResolvedEdge, min_confidence: Confidence) -> bool:
    if min_confidence == Confidence.HYPOTHESIS:
        return True
    return edge.confidence == Confidence.CONFIDENT


def query_callers(index: GraphIndex, request: CallersRequest) -> EdgesResult:
    """List symbols that call the given symbol."""
    symbol_id = resolve_symbol_ref(index, request.symbol)
    edges = []
    for resolved in index.incoming.get(symbol_id, []):
        if not _edge_meets_min_confidence(resolved, request.min_confidence):
            continue
        edges.append(
            to_mcp_edge(
                resolved,
                index.symbols_by_id,
                call_sites_by_id=index.call_sites_by_id,
            )
        )
        if len(edges) >= request.limit:
            break
    return EdgesResult(edges=edges)


def query_callees(index: GraphIndex, request: CalleesRequest) -> EdgesResult:
    """List symbols called by the given symbol."""
    symbol_id = resolve_symbol_ref(index, request.symbol)
    edges = []
    for resolved in index.outgoing.get(symbol_id, []):
        if not _edge_meets_min_confidence(resolved, request.min_confidence):
            continue
        edges.append(
            to_mcp_edge(
                resolved,
                index.symbols_by_id,
                call_sites_by_id=index.call_sites_by_id,
            )
        )
        if len(edges) >= request.limit:
            break
    return EdgesResult(edges=edges)
