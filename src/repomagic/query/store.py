"""Structure queries against Neo4j + Postgres dual store."""

from __future__ import annotations

from dataclasses import dataclass

from neo4j import Session
from sqlalchemy.orm import Session as OrmSession

from repomagic.graph.queries import ImportRelRecord, StructureSnapshot, query_import_rels, resolve_symbol_ref
from repomagic.mcp.contract import (
    CalleesRequest,
    CallersRequest,
    EdgesResult,
    PathItem,
    PathRequest,
    PathResult,
    SinkLabel,
)
from repomagic.query.context import QueryContext, resolve_query_context
from repomagic.query.enrich import (
    build_edges,
    evidence_ids_from_rels,
    fetch_evidence_by_ids,
    symbol_location,
    unresolved_items_for_symbols,
)
from repomagic.stages.ir import Confidence, SinkKind


def _normalize_path_prefix(path_prefix: str) -> str:
    return path_prefix.strip().strip("/")


def _file_path_matches_prefix(stored_path: str, path_prefix: str) -> bool:
    normalized = _normalize_path_prefix(path_prefix)
    if not normalized:
        return True
    return stored_path == normalized or stored_path.startswith(f"{normalized}/")


@dataclass(frozen=True)
class ImportsStoreRequest:
    repo: str
    file_path: str | None = None
    path_prefix: str = ""
    limit: int = 200


@dataclass(frozen=True)
class GraphImportEntry:
    file: str
    module_path: str
    import_id: str
    edge_id: str
    alias: str | None
    is_dot: bool
    is_blank: bool
    confidence: str
    method: str


@dataclass(frozen=True)
class ImportsStoreResult:
    found: bool
    imports: tuple[GraphImportEntry, ...] = ()


def _graph_import_entry(rel: ImportRelRecord) -> GraphImportEntry:
    return GraphImportEntry(
        file=rel.file_path,
        module_path=rel.module_path,
        import_id=rel.import_id,
        edge_id=rel.edge_id,
        alias=rel.alias,
        is_dot=rel.is_dot,
        is_blank=rel.is_blank,
        confidence=rel.confidence,
        method=rel.method,
    )


def query_imports_store(
    neo4j_session: Session,
    pg_session: OrmSession,
    request: ImportsStoreRequest,
) -> ImportsStoreResult:
    """List Neo4j :IMPORTS edges for the repo's last successful index run."""
    try:
        context = resolve_query_context(pg_session, request.repo)
    except FileNotFoundError:
        return ImportsStoreResult(found=False)

    rels = query_import_rels(
        neo4j_session,
        repo_id=context.repo_id,
        index_run_id=context.index_run_id,
        file_path=request.file_path,
    )

    normalized_prefix = _normalize_path_prefix(request.path_prefix)
    imports: list[GraphImportEntry] = []
    for rel in rels:
        if not _file_path_matches_prefix(rel.file_path, normalized_prefix):
            continue
        imports.append(_graph_import_entry(rel))
        if len(imports) >= request.limit:
            break

    return ImportsStoreResult(found=True, imports=tuple(imports))


def _load_context(
    neo4j_session: Session,
    pg_session: OrmSession,
    repo_key: str,
) -> tuple[QueryContext, StructureSnapshot]:
    context = resolve_query_context(pg_session, repo_key)
    snapshot = StructureSnapshot.load(
        neo4j_session,
        repo_id=context.repo_id,
        index_run_id=context.index_run_id,
    )
    return context, snapshot


def _edge_meets_min_confidence(rel_confidence: str, min_confidence: Confidence) -> bool:
    if min_confidence == Confidence.HYPOTHESIS:
        return True
    return rel_confidence == Confidence.CONFIDENT.value


def _edge_allowed(rel_confidence: str, *, include_hypotheses: bool) -> bool:
    if include_hypotheses:
        return True
    return rel_confidence == Confidence.CONFIDENT.value


def _symbol_sink_kinds(symbol: SymbolRecord) -> list[SinkKind]:
    if symbol.sink_kinds:
        return [SinkKind(kind) for kind in symbol.sink_kinds]
    if symbol.sink_kind is not None:
        return [SinkKind(symbol.sink_kind)]
    return []


def _sink_label(
    snapshot: StructureSnapshot,
    symbol_id: str,
    toward_kinds: set[SinkKind] | None,
) -> SinkLabel | None:
    symbol = snapshot.symbols_by_id.get(symbol_id)
    if symbol is None or not symbol.is_sink:
        return None
    kinds = _symbol_sink_kinds(symbol)
    if not kinds:
        return None
    matching = kinds
    if toward_kinds is not None:
        matching = [kind for kind in kinds if kind in toward_kinds]
    if not matching:
        return None
    return SinkLabel(kind=matching[0], location=symbol_location(symbol))


def query_callers_store(
    neo4j_session: Session,
    pg_session: OrmSession,
    request: CallersRequest,
) -> EdgesResult:
    _, snapshot = _load_context(neo4j_session, pg_session, request.repo)
    symbol_id = resolve_symbol_ref(snapshot, request.symbol)

    rels = []
    for rel in snapshot.incoming.get(symbol_id, []):
        if not _edge_meets_min_confidence(rel.confidence, request.min_confidence):
            continue
        rels.append(rel)
        if len(rels) >= request.limit:
            break

    evidence_by_id = fetch_evidence_by_ids(pg_session, evidence_ids_from_rels(rels))
    edges = build_edges(snapshot, rels, evidence_by_id)
    return EdgesResult(edges=edges)


def query_callees_store(
    neo4j_session: Session,
    pg_session: OrmSession,
    request: CalleesRequest,
) -> EdgesResult:
    _, snapshot = _load_context(neo4j_session, pg_session, request.repo)
    symbol_id = resolve_symbol_ref(snapshot, request.symbol)

    rels = []
    for rel in snapshot.outgoing.get(symbol_id, []):
        if not _edge_meets_min_confidence(rel.confidence, request.min_confidence):
            continue
        rels.append(rel)
        if len(rels) >= request.limit:
            break

    evidence_by_id = fetch_evidence_by_ids(pg_session, evidence_ids_from_rels(rels))
    edges = build_edges(snapshot, rels, evidence_by_id)
    return EdgesResult(edges=edges)


def query_path_store(
    neo4j_session: Session,
    pg_session: OrmSession,
    request: PathRequest,
) -> PathResult:
    context, snapshot = _load_context(neo4j_session, pg_session, request.repo)
    entry_id = resolve_symbol_ref(snapshot, request.entry)

    toward_kinds: set[SinkKind] | None = None
    if request.toward is not None:
        toward_kinds = {SinkKind(kind) for kind in request.toward}

    paths: list[PathItem] = []
    visited_symbol_ids: set[str] = {entry_id}

    def search(
        current_id: str,
        hop_rels: list,
        depth: int,
        path_visited: set[str],
    ) -> None:
        if len(paths) >= request.max_paths:
            return
        if depth > request.max_hops:
            return

        sink = _sink_label(snapshot, current_id, toward_kinds)
        if sink is not None and (depth > 0 or current_id == entry_id):
            evidence_by_id = fetch_evidence_by_ids(pg_session, evidence_ids_from_rels(hop_rels))
            hop_edges = build_edges(snapshot, hop_rels, evidence_by_id)
            paths.append(PathItem(hops=hop_edges, sink=sink))
            return

        for rel in snapshot.outgoing.get(current_id, []):
            if not _edge_allowed(rel.confidence, include_hypotheses=request.include_hypotheses):
                continue
            next_id = rel.to_symbol_id
            if next_id in path_visited:
                continue

            new_rels = hop_rels + [rel]
            new_depth = depth + 1
            visited_symbol_ids.add(next_id)

            sink_at_next = _sink_label(snapshot, next_id, toward_kinds)
            if sink_at_next is not None:
                evidence_by_id = fetch_evidence_by_ids(pg_session, evidence_ids_from_rels(new_rels))
                hop_edges = build_edges(snapshot, new_rels, evidence_by_id)
                paths.append(PathItem(hops=hop_edges, sink=sink_at_next))
                if len(paths) >= request.max_paths:
                    return
                continue

            if new_depth >= request.max_hops:
                continue

            search(next_id, new_rels, new_depth, path_visited | {next_id})

    search(entry_id, [], 0, {entry_id})

    unresolved = unresolved_items_for_symbols(
        pg_session,
        snapshot,
        repo_id=context.repo_id,
        index_run_id=context.index_run_id,
        visited_symbol_ids=visited_symbol_ids,
    )
    return PathResult(paths=paths, unresolved=unresolved)


__all__ = [
    "GraphImportEntry",
    "ImportsStoreRequest",
    "ImportsStoreResult",
    "query_callees_store",
    "query_callers_store",
    "query_imports_store",
    "query_path_store",
]
