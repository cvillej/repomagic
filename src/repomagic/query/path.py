"""Path query from entry toward labeled sinks."""

from __future__ import annotations

from repomagic.mcp.contract import PathItem, PathRequest, PathResult, SinkLabel
from repomagic.query.graph import GraphIndex
from repomagic.query.symbols import resolve_symbol_ref
from repomagic.query.unresolved import to_unresolved_item
from repomagic.stages.ir import Confidence, ResolvedEdge, SinkCandidate, SinkKind
from repomagic.stages.mcpmap import Edge, to_mcp_edge


def _edge_allowed(edge: ResolvedEdge, *, include_hypotheses: bool) -> bool:
    if include_hypotheses:
        return True
    return edge.confidence == Confidence.CONFIDENT


def _sink_for_symbol(
    index: GraphIndex,
    symbol_id: str,
    toward_kinds: set[SinkKind] | None,
) -> SinkCandidate | None:
    candidates = index.sink_candidates_by_symbol.get(symbol_id, [])
    for candidate in candidates:
        if toward_kinds is None or candidate.kind in toward_kinds:
            return candidate
    return None


def _to_mcp_edge(index: GraphIndex, edge: ResolvedEdge) -> Edge:
    return to_mcp_edge(
        edge,
        index.symbols_by_id,
        call_sites_by_id=index.call_sites_by_id,
    )


def _collect_unresolved(index: GraphIndex, visited_symbol_ids: set[str]) -> list:
    items = []
    seen_call_sites: set[str] = set()
    for unresolved in index.unresolved:
        call_site = index.call_sites_by_id.get(unresolved.call_site_id)
        if call_site is None:
            continue
        if call_site.enclosing_symbol_id not in visited_symbol_ids:
            continue
        if unresolved.call_site_id in seen_call_sites:
            continue
        seen_call_sites.add(unresolved.call_site_id)
        items.append(to_unresolved_item(unresolved, call_site))
    return items


def query_path(index: GraphIndex, request: PathRequest) -> PathResult:
    """Trace from entry toward sinks with confident vs hypothesis filtering."""
    entry_id = resolve_symbol_ref(index, request.entry)

    toward_kinds: set[SinkKind] | None = None
    if request.toward is not None:
        toward_kinds = {SinkKind(kind) for kind in request.toward}

    paths: list[PathItem] = []
    visited_symbol_ids: set[str] = {entry_id}

    def search(
        current_id: str,
        hop_edges: list[Edge],
        depth: int,
        path_visited: set[str],
    ) -> None:
        if len(paths) >= request.max_paths:
            return
        if depth > request.max_hops:
            return

        sink = _sink_for_symbol(index, current_id, toward_kinds)
        if sink is not None and (
            depth > 0 or (current_id == entry_id and sink.call_site_id is not None)
        ):
            paths.append(
                PathItem(
                    hops=list(hop_edges),
                    sink=SinkLabel(kind=sink.kind, location=sink.location),
                )
            )
            return

        for edge in index.outgoing.get(current_id, []):
            if not _edge_allowed(edge, include_hypotheses=request.include_hypotheses):
                continue
            next_id = edge.to_symbol_id
            if next_id in path_visited:
                continue

            mcp_edge = _to_mcp_edge(index, edge)
            new_hops = hop_edges + [mcp_edge]
            new_depth = depth + 1
            visited_symbol_ids.add(next_id)

            sink_at_next = _sink_for_symbol(index, next_id, toward_kinds)
            if sink_at_next is not None:
                paths.append(
                    PathItem(
                        hops=new_hops,
                        sink=SinkLabel(kind=sink_at_next.kind, location=sink_at_next.location),
                    )
                )
                if len(paths) >= request.max_paths:
                    return
                continue

            if new_depth >= request.max_hops:
                continue

            search(next_id, new_hops, new_depth, path_visited | {next_id})

    search(entry_id, [], 0, {entry_id})

    unresolved = _collect_unresolved(index, visited_symbol_ids)
    return PathResult(paths=paths, unresolved=unresolved)
