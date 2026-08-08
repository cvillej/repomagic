"""Same-file Resolve stage — confident same_file_ast edges only."""

from __future__ import annotations

from repomagic.stages.ir import (
    Confidence,
    EdgeEvidence,
    ExtractBundle,
    ResolutionMethod,
    ResolvedEdge,
    ResolveResult,
    Symbol,
    SymbolKind,
    UnresolvedCall,
    UnresolvedReason,
)


class SameFileResolver:
    """Resolve call sites to same-file function symbols."""

    def resolve(self, bundle: ExtractBundle) -> ResolveResult:
        symbols_by_file: dict[str, list[Symbol]] = {}
        for symbol in bundle.symbols:
            if symbol.kind != SymbolKind.FUNC:
                continue
            symbols_by_file.setdefault(symbol.location.file, []).append(symbol)

        edges: list[ResolvedEdge] = []
        unresolved: list[UnresolvedCall] = []

        for call_site in bundle.call_sites:
            if call_site.selector_parts or call_site.receiver_expr:
                unresolved.append(
                    UnresolvedCall(
                        call_site_id=call_site.id,
                        reason=UnresolvedReason.OTHER,
                        note="Method/selector calls not resolved in same-file v0",
                    )
                )
                continue

            candidates = [
                symbol
                for symbol in symbols_by_file.get(call_site.file, [])
                if symbol.name == call_site.callee_name
            ]

            if len(candidates) == 0:
                unresolved.append(
                    UnresolvedCall(
                        call_site_id=call_site.id,
                        reason=UnresolvedReason.NO_CANDIDATE,
                        candidates_considered=0,
                    )
                )
                continue

            if len(candidates) > 1:
                unresolved.append(
                    UnresolvedCall(
                        call_site_id=call_site.id,
                        reason=UnresolvedReason.AMBIGUOUS,
                        candidates_considered=len(candidates),
                    )
                )
                continue

            target = candidates[0]
            edges.append(
                ResolvedEdge(
                    from_symbol_id=call_site.enclosing_symbol_id,
                    to_symbol_id=target.id,
                    call_site_id=call_site.id,
                    confidence=Confidence.CONFIDENT,
                    method=ResolutionMethod.SAME_FILE_AST,
                    evidence=EdgeEvidence(
                        call_site_id=call_site.id,
                        import_id=None,
                        note=f"Same-file identifier {call_site.callee_name}",
                    ),
                )
            )

        return ResolveResult(edges=edges, unresolved=unresolved)
