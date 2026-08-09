"""In-memory graph index built from parse → extract → resolve output."""

from __future__ import annotations

from repomagic.stages.ir import (
    CallSite,
    ExtractBundle,
    ResolvedEdge,
    ResolveResult,
    SinkCandidate,
    Symbol,
    UnresolvedCall,
)


class GraphIndex:
    """Thin in-memory adjacency index for path and neighborhood queries."""

    def __init__(
        self,
        *,
        repo_key: str,
        symbols_by_id: dict[str, Symbol],
        call_sites_by_id: dict[str, CallSite],
        outgoing: dict[str, list[ResolvedEdge]],
        incoming: dict[str, list[ResolvedEdge]],
        sink_candidates_by_symbol: dict[str, list[SinkCandidate]],
        unresolved: list[UnresolvedCall],
    ) -> None:
        self.repo_key = repo_key
        self.symbols_by_id = symbols_by_id
        self.call_sites_by_id = call_sites_by_id
        self.outgoing = outgoing
        self.incoming = incoming
        self.sink_candidates_by_symbol = sink_candidates_by_symbol
        self.unresolved = unresolved

    @classmethod
    def from_pipeline(
        cls,
        bundle: ExtractBundle,
        resolve: ResolveResult,
        *,
        extra_edges: list[ResolvedEdge] | None = None,
    ) -> GraphIndex:
        """Build an index from one pipeline run."""
        symbols_by_id = {symbol.id: symbol for symbol in bundle.symbols}
        call_sites_by_id = {call_site.id: call_site for call_site in bundle.call_sites}
        sink_candidates_by_symbol: dict[str, list[SinkCandidate]] = {}
        for candidate in bundle.sink_candidates:
            sink_candidates_by_symbol.setdefault(candidate.symbol_id, []).append(candidate)

        edges = list(resolve.edges)
        if extra_edges:
            edges.extend(extra_edges)

        outgoing: dict[str, list[ResolvedEdge]] = {}
        incoming: dict[str, list[ResolvedEdge]] = {}
        for edge in edges:
            outgoing.setdefault(edge.from_symbol_id, []).append(edge)
            incoming.setdefault(edge.to_symbol_id, []).append(edge)

        return cls(
            repo_key=bundle.repo_key,
            symbols_by_id=symbols_by_id,
            call_sites_by_id=call_sites_by_id,
            outgoing=outgoing,
            incoming=incoming,
            sink_candidates_by_symbol=sink_candidates_by_symbol,
            unresolved=list(resolve.unresolved),
        )
