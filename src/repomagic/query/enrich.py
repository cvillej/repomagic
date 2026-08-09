"""Map Neo4j structure rows and Postgres provenance to MCP contract shapes."""

from __future__ import annotations

from uuid import UUID

from neo4j import Session
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from repomagic.graph.queries import CallRelRecord, StructureSnapshot, SymbolRecord, find_enclosing_symbol_id
from repomagic.mcp.contract import UnresolvedItem
from repomagic.provenance.models import Evidence, Unresolved
from repomagic.stages.ir import Confidence, Location, ResolutionMethod
from repomagic.stages.mcpmap import Edge


def call_site_location(call_site_id: str) -> Location | None:
    """Parse ``cs:{file}:{line}`` (optional ``:{callee}`` suffix) into an MCP Location."""
    if not call_site_id.startswith("cs:"):
        return None
    rest = call_site_id.removeprefix("cs:")
    parts = rest.rsplit(":", 2)
    if len(parts) == 3 and not parts[2].isdigit():
        file_path, line_str, _callee = parts
    else:
        file_path, line_str = rest.rsplit(":", 1)
    line = int(line_str)
    return Location(file=file_path, start_line=line, end_line=line)


def symbol_location(symbol: SymbolRecord) -> Location:
    return Location(
        file=symbol.file_path,
        start_line=symbol.start_line,
        end_line=symbol.end_line,
        symbol=symbol.name,
    )


def fetch_evidence_by_ids(
    session: OrmSession,
    evidence_ids: list[str],
) -> dict[str, Evidence]:
    if not evidence_ids:
        return {}
    uuids = [UUID(value) for value in evidence_ids]
    rows = session.scalars(select(Evidence).where(Evidence.id.in_(uuids))).all()
    return {str(row.id): row for row in rows}


def build_edge(
    snapshot: StructureSnapshot,
    rel: CallRelRecord,
    evidence_by_id: dict[str, Evidence],
) -> Edge:
    from_symbol = snapshot.symbols_by_id[rel.from_symbol_id]
    to_symbol = snapshot.symbols_by_id[rel.to_symbol_id]
    evidence = evidence_by_id.get(rel.evidence_id) if rel.evidence_id else None

    confidence = Confidence(evidence.confidence.value if evidence else rel.confidence)
    method = ResolutionMethod(evidence.method.value if evidence else rel.method)
    call_site = call_site_location(rel.call_site_id)

    return Edge(
        from_=symbol_location(from_symbol),
        to=symbol_location(to_symbol),
        confidence=confidence,
        method=method,
        call_site=call_site,
    )


def build_edges(
    snapshot: StructureSnapshot,
    rels: list[CallRelRecord],
    evidence_by_id: dict[str, Evidence],
) -> list[Edge]:
    return [build_edge(snapshot, rel, evidence_by_id) for rel in rels]


def evidence_ids_from_rels(rels: list[CallRelRecord]) -> list[str]:
    return [rel.evidence_id for rel in rels if rel.evidence_id]


def unresolved_items_for_symbols(
    pg_session: OrmSession,
    snapshot: StructureSnapshot,
    *,
    repo_id: int,
    index_run_id: int,
    visited_symbol_ids: set[str],
) -> list[UnresolvedItem]:
    rows = pg_session.scalars(
        select(Unresolved).where(
            Unresolved.repo_id == repo_id,
            Unresolved.index_run_id == index_run_id,
        )
    ).all()

    items: list[UnresolvedItem] = []
    seen_call_sites: set[str] = set()
    for row in rows:
        if row.call_site_id in seen_call_sites:
            continue
        call_site = call_site_location(row.call_site_id)
        if call_site is None:
            continue
        enclosing = find_enclosing_symbol_id(
            snapshot,
            file_path=call_site.file,
            line=call_site.start_line,
        )
        if enclosing is None or enclosing not in visited_symbol_ids:
            continue
        seen_call_sites.add(row.call_site_id)
        items.append(
            UnresolvedItem(
                call_site=call_site,
                reason=row.reason.value,
                method=ResolutionMethod.UNRESOLVED,
                note=row.note,
            )
        )
    return items


__all__ = [
    "build_edge",
    "build_edges",
    "call_site_location",
    "evidence_ids_from_rels",
    "fetch_evidence_by_ids",
    "symbol_location",
    "unresolved_items_for_symbols",
]
