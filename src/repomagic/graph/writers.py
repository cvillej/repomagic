"""Structure writers: IR symbols and resolved edges to Neo4j + provenance."""

from __future__ import annotations

from neo4j import Session
from sqlalchemy.orm import Session as OrmSession

from repomagic.graph.ids import make_edge_id, make_imports_edge_id
from repomagic.provenance.models import (
    EdgeConfidence,
    Evidence,
    Unresolved,
)
from repomagic.provenance.models import (
    ResolutionMethod as ProvResolutionMethod,
)
from repomagic.provenance.models import (
    UnresolvedReason as ProvUnresolvedReason,
)
from repomagic.stages.ir import (
    Confidence,
    EntryCandidate,
    Import,
    ResolutionMethod,
    ResolveResult,
    SinkCandidate,
    Symbol,
    UnresolvedReason,
)

IMPORT_CONFIDENCE = "confident"
IMPORT_METHOD = "extract_decl"

UPSERT_SYMBOL = """
MERGE (s:Symbol {repo_id: $repo_id, symbol_id: $symbol_id})
SET s.name = $name,
    s.qualified_name = $qualified_name,
    s.kind = $kind,
    s.file_path = $file_path,
    s.start_line = $start_line,
    s.end_line = $end_line,
    s.package_path = $package_path,
    s.index_run_id = $index_run_id,
    s.is_entry = $is_entry,
    s.is_sink = $is_sink,
    s.sink_kind = $sink_kind,
    s.sink_kinds = $sink_kinds
"""

CREATE_CALLS = """
MATCH (from:Symbol {repo_id: $repo_id, symbol_id: $from_symbol_id})
MATCH (to:Symbol {repo_id: $repo_id, symbol_id: $to_symbol_id})
CREATE (from)-[r:CALLS {edge_id: $edge_id}]->(to)
SET r.repo_id = $repo_id,
    r.index_run_id = $index_run_id,
    r.evidence_id = $evidence_id,
    r.call_site_id = $call_site_id,
    r.confidence = $confidence,
    r.method = $method
"""

UPSERT_FILE = """
MERGE (f:File {repo_id: $repo_id, path: $path})
SET f.index_run_id = $index_run_id,
    f.language = $language
"""

UPSERT_PACKAGE = """
MERGE (p:Package {repo_id: $repo_id, module_path: $module_path})
SET p.index_run_id = $index_run_id
"""

CREATE_IMPORTS = """
MATCH (f:File {repo_id: $repo_id, path: $file_path})
MATCH (p:Package {repo_id: $repo_id, module_path: $module_path})
CREATE (f)-[r:IMPORTS {edge_id: $edge_id}]->(p)
SET r.repo_id = $repo_id,
    r.index_run_id = $index_run_id,
    r.import_id = $import_id,
    r.alias = $alias,
    r.is_dot = $is_dot,
    r.is_blank = $is_blank,
    r.confidence = $confidence,
    r.method = $method
"""


def _to_edge_confidence(confidence: Confidence) -> EdgeConfidence:
    return EdgeConfidence(confidence.value)


def _to_resolution_method(method: ResolutionMethod) -> ProvResolutionMethod:
    return ProvResolutionMethod(method.value)


def _to_unresolved_reason(reason: UnresolvedReason) -> ProvUnresolvedReason:
    return ProvUnresolvedReason(reason.value)


def _package_path_from_symbol(symbol: Symbol) -> str | None:
    if symbol.package_id.startswith("pkg:"):
        return symbol.package_id.removeprefix("pkg:")
    return symbol.package_id or None


def _entry_sink_maps(
    entry_candidates: list[EntryCandidate],
    sink_candidates: list[SinkCandidate],
) -> tuple[set[str], dict[str, list[str]]]:
    entry_ids = {candidate.symbol_id for candidate in entry_candidates}
    sink_kinds: dict[str, list[str]] = {}
    for candidate in sink_candidates:
        kinds = sink_kinds.setdefault(candidate.symbol_id, [])
        value = candidate.kind.value
        if value not in kinds:
            kinds.append(value)
    return entry_ids, sink_kinds


def _upsert_symbols(
    session: Session,
    *,
    repo_id: int,
    index_run_id: int,
    symbols: list[Symbol],
    entry_ids: set[str],
    sink_kinds: dict[str, list[str]],
) -> None:
    for symbol in symbols:
        kinds = sink_kinds.get(symbol.id, [])
        session.run(
            UPSERT_SYMBOL,
            repo_id=repo_id,
            symbol_id=symbol.id,
            name=symbol.name,
            qualified_name=symbol.qualified_name,
            kind=symbol.kind.value,
            file_path=symbol.location.file,
            start_line=symbol.location.start_line,
            end_line=symbol.location.end_line,
            package_path=_package_path_from_symbol(symbol),
            index_run_id=index_run_id,
            is_entry=symbol.id in entry_ids,
            is_sink=bool(kinds),
            sink_kind=kinds[0] if kinds else None,
            sink_kinds=kinds,
        )


def _write_imports(
    session: Session,
    *,
    repo_id: int,
    index_run_id: int,
    imports: list[Import],
    file_languages: dict[str, str] | None = None,
) -> None:
    if not imports:
        return

    languages = file_languages or {}
    file_paths = {imp.file for imp in imports}
    module_paths = {imp.imported_path for imp in imports}

    for path in sorted(file_paths):
        session.run(
            UPSERT_FILE,
            repo_id=repo_id,
            path=path,
            index_run_id=index_run_id,
            language=languages.get(path),
        )

    for module_path in sorted(module_paths):
        session.run(
            UPSERT_PACKAGE,
            repo_id=repo_id,
            module_path=module_path,
            index_run_id=index_run_id,
        )

    for imp in imports:
        session.run(
            CREATE_IMPORTS,
            repo_id=repo_id,
            index_run_id=index_run_id,
            file_path=imp.file,
            module_path=imp.imported_path,
            edge_id=make_imports_edge_id(repo_id, index_run_id, imp.id),
            import_id=imp.id,
            alias=imp.alias,
            is_dot=imp.is_dot,
            is_blank=imp.is_blank,
            confidence=IMPORT_CONFIDENCE,
            method=IMPORT_METHOD,
        )


def write_structure_run(
    neo4j: Session,
    provenance: OrmSession,
    *,
    repo_id: int,
    index_run_id: int,
    symbols: list[Symbol],
    entry_candidates: list[EntryCandidate],
    sink_candidates: list[SinkCandidate],
    resolve_result: ResolveResult,
    imports: list[Import] | None = None,
    file_languages: dict[str, str] | None = None,
) -> None:
    """Persist one index run's structure to provenance and Neo4j.

    Write order: upsert symbols, insert evidence rows, create CALLS relationships,
    insert unresolved rows, then upsert File/Package nodes and IMPORTS relationships.
    Caller owns the provenance transaction boundary.
    """
    entry_ids, sink_kinds = _entry_sink_maps(entry_candidates, sink_candidates)
    _upsert_symbols(
        neo4j,
        repo_id=repo_id,
        index_run_id=index_run_id,
        symbols=symbols,
        entry_ids=entry_ids,
        sink_kinds=sink_kinds,
    )

    for edge in resolve_result.edges:
        edge_id = make_edge_id(
            repo_id,
            index_run_id,
            edge.from_symbol_id,
            edge.to_symbol_id,
            edge.call_site_id,
        )
        evidence = Evidence(
            edge_id=edge_id,
            repo_id=repo_id,
            index_run_id=index_run_id,
            from_symbol_id=edge.from_symbol_id,
            to_symbol_id=edge.to_symbol_id,
            call_site_id=edge.call_site_id,
            import_id=edge.evidence.import_id,
            confidence=_to_edge_confidence(edge.confidence),
            method=_to_resolution_method(edge.method),
            note=edge.evidence.note,
        )
        provenance.add(evidence)
        provenance.flush()

        neo4j.run(
            CREATE_CALLS,
            repo_id=repo_id,
            index_run_id=index_run_id,
            from_symbol_id=edge.from_symbol_id,
            to_symbol_id=edge.to_symbol_id,
            edge_id=edge_id,
            evidence_id=str(evidence.id),
            call_site_id=edge.call_site_id,
            confidence=edge.confidence.value,
            method=edge.method.value,
        )

    written_call_sites: set[str] = set()
    for unresolved in resolve_result.unresolved:
        if unresolved.call_site_id in written_call_sites:
            continue
        written_call_sites.add(unresolved.call_site_id)
        provenance.add(
            Unresolved(
                repo_id=repo_id,
                index_run_id=index_run_id,
                call_site_id=unresolved.call_site_id,
                reason=_to_unresolved_reason(unresolved.reason),
                candidates_considered=unresolved.candidates_considered,
                note=unresolved.note,
            )
        )

    _write_imports(
        neo4j,
        repo_id=repo_id,
        index_run_id=index_run_id,
        imports=imports or [],
        file_languages=file_languages,
    )


def delete_repo_structure(session: Session, repo_id: int) -> None:
    """Remove all structure nodes and relationships for a repo partition."""
    session.run(
        """
        MATCH ()-[r:IMPORTS {repo_id: $repo_id}]-()
        DELETE r
        """,
        repo_id=repo_id,
    )
    session.run(
        """
        MATCH (f:File {repo_id: $repo_id})
        DELETE f
        """,
        repo_id=repo_id,
    )
    session.run(
        """
        MATCH (p:Package {repo_id: $repo_id})
        DELETE p
        """,
        repo_id=repo_id,
    )
    session.run(
        """
        MATCH ()-[r:CALLS {repo_id: $repo_id}]-()
        DELETE r
        """,
        repo_id=repo_id,
    )
    session.run(
        """
        MATCH (s:Symbol {repo_id: $repo_id})
        DELETE s
        """,
        repo_id=repo_id,
    )


__all__ = ["delete_repo_structure", "write_structure_run"]
