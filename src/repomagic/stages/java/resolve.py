"""Java Resolve stage — same-file and import-aware resolution."""

from __future__ import annotations

from repomagic.stages.ir import (
    Confidence,
    ExtractBundle,
    Import,
    ResolutionMethod,
    ResolvedEdge,
    ResolveResult,
    Symbol,
    SymbolKind,
    UnresolvedCall,
    UnresolvedReason,
)


class JavaResolver:
    """Resolve Java call sites with same-file and import-aware rules."""

    def resolve(self, bundle: ExtractBundle) -> ResolveResult:
        indexes = _BundleIndexes(bundle)
        edges: list[ResolvedEdge] = []
        unresolved: list[UnresolvedCall] = []

        for call_site in bundle.call_sites:
            confident_edge = self._resolve_call_site(call_site, indexes)
            if confident_edge is not None:
                edges.append(confident_edge)
            else:
                if self._should_name_heuristic(call_site, indexes):
                    edges.extend(self._name_heuristic_edges(call_site, indexes))
                unresolved.append(indexes.unresolved_for(call_site))

        return ResolveResult(edges=edges, unresolved=unresolved)

    def _resolve_call_site(
        self,
        call_site,
        indexes: _BundleIndexes,
    ) -> ResolvedEdge | None:
        if not call_site.selector_parts:
            return self._resolve_bare_call(call_site, indexes)

        parts = call_site.selector_parts
        if len(parts) == 2 and indexes.import_for_alias(call_site.file, parts[0]) is not None:
            return self._resolve_import_qualified(call_site, indexes, parts[0], parts[1])

        if len(parts) >= 2:
            return self._resolve_type_method_call(call_site, indexes, parts[0], parts[-1])

        return None

    def _should_name_heuristic(self, call_site, indexes: _BundleIndexes) -> bool:
        parts = call_site.selector_parts
        if not parts:
            return True
        return not (
            len(parts) == 2 and indexes.import_for_alias(call_site.file, parts[0]) is not None
        )

    def _name_heuristic_edges(self, call_site, indexes: _BundleIndexes) -> list[ResolvedEdge]:
        method_name = call_site.callee_name
        if call_site.selector_parts:
            method_name = call_site.selector_parts[-1]

        candidates = indexes.symbols_named(
            method_name,
            exclude_symbol_id=call_site.enclosing_symbol_id,
        )
        return [
            indexes.edge(
                call_site,
                target,
                method=ResolutionMethod.NAME_HEURISTIC,
                confidence=Confidence.HYPOTHESIS,
                note=f"Name-only match on {method_name} without import proof",
            )
            for target in candidates
        ]

    def _resolve_bare_call(self, call_site, indexes: _BundleIndexes) -> ResolvedEdge | None:
        candidates = indexes.same_file_candidates(call_site)
        if len(candidates) == 0:
            return None
        if len(candidates) > 1:
            indexes.mark_ambiguous(call_site.id, len(candidates))
            return None
        return indexes.edge(
            call_site,
            candidates[0],
            method=ResolutionMethod.SAME_FILE_AST,
            note=f"Same-file method {call_site.callee_name}",
        )

    def _resolve_import_qualified(
        self,
        call_site,
        indexes: _BundleIndexes,
        alias: str,
        method_name: str,
    ) -> ResolvedEdge | None:
        import_binding = indexes.import_for_alias(call_site.file, alias)
        if import_binding is None:
            return None
        candidates = indexes.symbols_in_import(import_binding, method_name)
        if len(candidates) == 0:
            return None
        if len(candidates) > 1:
            indexes.mark_ambiguous(call_site.id, len(candidates))
            return None
        return indexes.edge(
            call_site,
            candidates[0],
            method=ResolutionMethod.IMPORT_RESOLVED,
            import_id=import_binding.id,
            note=(
                f"Selector {alias}.{method_name} bound via import "
                f"to {import_binding.imported_path}"
            ),
        )

    def _resolve_type_method_call(
        self,
        call_site,
        indexes: _BundleIndexes,
        type_name: str,
        method_name: str,
    ) -> ResolvedEdge | None:
        import_binding = indexes.import_for_alias(call_site.file, type_name)
        if import_binding is None:
            indexes.mark_framework_opaque(
                call_site.id,
                f"Type receiver {type_name}.{method_name} not resolved without import proof",
            )
            return None
        return self._resolve_import_qualified(call_site, indexes, type_name, method_name)


class _BundleIndexes:
    def __init__(self, bundle: ExtractBundle) -> None:
        self.bundle = bundle
        self.symbol_by_id = {symbol.id: symbol for symbol in bundle.symbols}
        self._ambiguous: dict[str, int] = {}
        self._framework_opaque: dict[str, str] = {}

        self._alias_by_file: dict[str, dict[str, Import]] = {}
        for imp in bundle.imports:
            if imp.alias and not imp.is_blank:
                self._alias_by_file.setdefault(imp.file, {})[imp.alias] = imp

        self._module_to_package: dict[str, str] = {}
        for package in bundle.packages:
            if package.module_path:
                self._module_to_package[package.module_path] = package.id

        self._symbols_by_package: dict[str, list[Symbol]] = {}
        for symbol in bundle.symbols:
            self._symbols_by_package.setdefault(symbol.package_id, []).append(symbol)

    def import_for_alias(self, file_path: str, alias: str) -> Import | None:
        return self._alias_by_file.get(file_path, {}).get(alias)

    def symbols_in_import(self, import_binding: Import, name: str) -> list[Symbol]:
        imported = import_binding.imported_path
        prefix = f"{imported}."
        return [
            symbol
            for symbol in self.bundle.symbols
            if symbol.name == name
            and symbol.kind == SymbolKind.METHOD
            and (
                symbol.qualified_name == f"{imported}.{name}"
                or symbol.qualified_name.startswith(prefix)
            )
        ]

    def same_file_candidates(self, call_site) -> list[Symbol]:
        return [
            symbol
            for symbol in self._symbols_by_package.get(
                self._package_for_file(call_site.file), []
            )
            if symbol.location.file == call_site.file
            and symbol.name == call_site.callee_name
            and symbol.kind == SymbolKind.METHOD
        ]

    def symbols_named(
        self,
        name: str,
        *,
        exclude_symbol_id: str | None = None,
    ) -> list[Symbol]:
        return [
            symbol
            for symbol in self.bundle.symbols
            if symbol.name == name
            and symbol.kind == SymbolKind.METHOD
            and symbol.id != exclude_symbol_id
        ]

    def _package_for_file(self, file_path: str) -> str | None:
        for package in self.bundle.packages:
            if package.file == file_path:
                return package.id
        return None

    def mark_ambiguous(self, call_site_id: str, count: int) -> None:
        self._ambiguous[call_site_id] = count

    def mark_framework_opaque(self, call_site_id: str, note: str) -> None:
        self._framework_opaque[call_site_id] = note

    def unresolved_for(self, call_site) -> UnresolvedCall:
        if call_site.id in self._framework_opaque:
            return UnresolvedCall(
                call_site_id=call_site.id,
                reason=UnresolvedReason.FRAMEWORK_OPAQUE,
                note=self._framework_opaque[call_site.id],
            )
        if call_site.id in self._ambiguous:
            return UnresolvedCall(
                call_site_id=call_site.id,
                reason=UnresolvedReason.AMBIGUOUS,
                candidates_considered=self._ambiguous[call_site.id],
            )
        if call_site.selector_parts:
            return UnresolvedCall(
                call_site_id=call_site.id,
                reason=UnresolvedReason.FRAMEWORK_OPAQUE,
                note="Selector call not resolved without import proof",
            )
        return UnresolvedCall(
            call_site_id=call_site.id,
            reason=UnresolvedReason.NO_CANDIDATE,
            candidates_considered=0,
        )

    def edge(
        self,
        call_site,
        target: Symbol,
        *,
        method: ResolutionMethod,
        confidence: Confidence = Confidence.CONFIDENT,
        import_id: str | None = None,
        note: str,
    ) -> ResolvedEdge:
        from repomagic.stages.ir import EdgeEvidence

        return ResolvedEdge(
            from_symbol_id=call_site.enclosing_symbol_id,
            to_symbol_id=target.id,
            call_site_id=call_site.id,
            confidence=confidence,
            method=method,
            evidence=EdgeEvidence(
                call_site_id=call_site.id,
                import_id=import_id,
                note=note,
            ),
        )
