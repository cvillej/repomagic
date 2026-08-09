"""TypeScript/JavaScript Resolve stage — same-file and import-aware resolution."""

from __future__ import annotations

from repomagic.stages.ir import (
    Confidence,
    EdgeEvidence,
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


class TypeScriptResolver:
    """Resolve TS/JS call sites with same-file and import-aware rules."""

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

        if len(parts) >= 2 and parts[0] in indexes.import_for_file(call_site.file):
            return self._resolve_import_qualified(call_site, indexes, parts[0], parts[-1])

        if len(parts) >= 3 and parts[0] == "prisma":
            indexes.mark_framework_opaque(
                call_site.id,
                f"Prisma client call prisma.{'.'.join(parts[1:])} treated as sink site",
            )
            return None

        if len(parts) >= 2:
            indexes.mark_framework_opaque(
                call_site.id,
                "Member call not resolved without import proof",
            )
            return None

        return None

    def _should_name_heuristic(self, call_site, indexes: _BundleIndexes) -> bool:
        parts = call_site.selector_parts
        if not parts:
            return True
        if len(parts) == 2 and indexes.import_for_alias(call_site.file, parts[0]) is not None:
            return False
        return True

    def _name_heuristic_edges(self, call_site, indexes: _BundleIndexes) -> list[ResolvedEdge]:
        method_name = call_site.callee_name
        if call_site.selector_parts:
            method_name = call_site.selector_parts[-1]

        candidates = indexes.symbols_named(
            method_name,
            exclude_symbol_id=call_site.enclosing_symbol_id,
            prefer_module=indexes.module_for_file(call_site.file),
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
        import_binding = indexes.import_for_alias(call_site.file, call_site.callee_name)
        if import_binding is not None:
            candidates = indexes.symbols_for_import(import_binding)
            if len(candidates) == 1:
                return indexes.edge(
                    call_site,
                    candidates[0],
                    method=ResolutionMethod.IMPORT_RESOLVED,
                    import_id=import_binding.id,
                    note=(
                        f"Bare call {call_site.callee_name} bound via import "
                        f"to {import_binding.imported_path}"
                    ),
                )
            if len(candidates) > 1:
                indexes.mark_ambiguous(call_site.id, len(candidates))
                return None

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
            note=f"Same-file call {call_site.callee_name}",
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

        self._file_to_module: dict[str, str] = {}
        for package in bundle.packages:
            if package.file and package.module_path:
                self._file_to_module[package.file] = package.module_path

    def import_for_file(self, file_path: str) -> dict[str, Import]:
        return self._alias_by_file.get(file_path, {})

    def import_for_alias(self, file_path: str, alias: str) -> Import | None:
        return self._alias_by_file.get(file_path, {}).get(alias)

    def module_for_file(self, file_path: str) -> str | None:
        return self._file_to_module.get(file_path)

    def symbols_for_import(self, import_binding: Import) -> list[Symbol]:
        imported = import_binding.imported_path
        if "." in imported:
            module_path, name = imported.rsplit(".", 1)
            package_id = self._module_to_package.get(module_path)
            if package_id is None:
                return []
            return [
                symbol
                for symbol in self._symbols_by_package.get(package_id, [])
                if symbol.name == name and symbol.kind == SymbolKind.FUNC
            ]
        package_id = self._module_to_package.get(imported)
        if package_id is None:
            return []
        return [
            symbol
            for symbol in self._symbols_by_package.get(package_id, [])
            if symbol.kind == SymbolKind.FUNC
        ]

    def symbols_in_import(self, import_binding: Import, name: str) -> list[Symbol]:
        if import_binding.imported_path.endswith(f".{name}"):
            return self.symbols_for_import(import_binding)
        module_path = import_binding.imported_path
        package_id = self._module_to_package.get(module_path)
        if package_id is None:
            base = module_path.rsplit(".", 1)[0]
            package_id = self._module_to_package.get(base)
        if package_id is None:
            return []
        return [
            symbol
            for symbol in self._symbols_by_package.get(package_id, [])
            if symbol.name == name and symbol.kind == SymbolKind.FUNC
        ]

    def same_file_candidates(self, call_site) -> list[Symbol]:
        return [
            symbol
            for symbol in self._symbols_by_package.get(
                self._package_for_file(call_site.file), []
            )
            if symbol.location.file == call_site.file
            and symbol.name == call_site.callee_name
            and symbol.kind == SymbolKind.FUNC
        ]

    def symbols_named(
        self,
        name: str,
        *,
        exclude_symbol_id: str | None = None,
        prefer_module: str | None = None,
    ) -> list[Symbol]:
        matches = [
            symbol
            for symbol in self.bundle.symbols
            if symbol.name == name
            and symbol.kind == SymbolKind.FUNC
            and symbol.id != exclude_symbol_id
        ]
        if prefer_module is not None and matches:
            preferred = [
                symbol
                for symbol in matches
                if symbol.package_id == f"pkg:{prefer_module}"
            ]
            if preferred:
                return preferred
        return matches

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
                note="Member call not resolved without import proof",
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
