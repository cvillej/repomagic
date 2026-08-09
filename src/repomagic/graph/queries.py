"""Neo4j read queries for structure MCP cutover."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath

from neo4j import Session

from repomagic.mcp.contract import SymbolRef
from repomagic.query.errors import SymbolRefError


@dataclass(frozen=True)
class SymbolRecord:
    symbol_id: str
    name: str
    qualified_name: str | None
    file_path: str
    start_line: int
    end_line: int | None
    is_entry: bool
    is_sink: bool
    sink_kind: str | None
    sink_kinds: list[str] | None = None


@dataclass(frozen=True)
class CallRelRecord:
    from_symbol_id: str
    to_symbol_id: str
    confidence: str
    method: str
    call_site_id: str
    evidence_id: str | None


@dataclass(frozen=True)
class ImportRelRecord:
    file_path: str
    module_path: str
    edge_id: str
    import_id: str
    alias: str | None
    is_dot: bool
    is_blank: bool
    confidence: str
    method: str
    language: str | None = None


@dataclass
class StructureSnapshot:
    symbols_by_id: dict[str, SymbolRecord]
    outgoing: dict[str, list[CallRelRecord]]
    incoming: dict[str, list[CallRelRecord]]

    @classmethod
    def load(cls, session: Session, *, repo_id: int, index_run_id: int) -> StructureSnapshot:
        symbol_rows = session.run(
            """
            MATCH (s:Symbol {repo_id: $repo_id})
            RETURN s.symbol_id AS symbol_id,
                   s.name AS name,
                   s.qualified_name AS qualified_name,
                   s.file_path AS file_path,
                   s.start_line AS start_line,
                   s.end_line AS end_line,
                   coalesce(s.is_entry, false) AS is_entry,
                   coalesce(s.is_sink, false) AS is_sink,
                   s.sink_kind AS sink_kind,
                   s.sink_kinds AS sink_kinds
            """,
            repo_id=repo_id,
        ).data()

        symbols_by_id: dict[str, SymbolRecord] = {}
        for row in symbol_rows:
            record = SymbolRecord(
                symbol_id=row["symbol_id"],
                name=row["name"],
                qualified_name=row["qualified_name"],
                file_path=row["file_path"],
                start_line=row["start_line"],
                end_line=row["end_line"],
                is_entry=bool(row["is_entry"]),
                is_sink=bool(row["is_sink"]),
                sink_kind=row["sink_kind"],
                sink_kinds=row.get("sink_kinds") or None,
            )
            symbols_by_id[record.symbol_id] = record

        edge_rows = session.run(
            """
            MATCH (from:Symbol {repo_id: $repo_id})-[r:CALLS]->(to:Symbol {repo_id: $repo_id})
            WHERE r.repo_id = $repo_id AND r.index_run_id = $index_run_id
            RETURN from.symbol_id AS from_symbol_id,
                   to.symbol_id AS to_symbol_id,
                   r.confidence AS confidence,
                   r.method AS method,
                   r.call_site_id AS call_site_id,
                   r.evidence_id AS evidence_id
            ORDER BY r.call_site_id
            """,
            repo_id=repo_id,
            index_run_id=index_run_id,
        ).data()

        outgoing: dict[str, list[CallRelRecord]] = {}
        incoming: dict[str, list[CallRelRecord]] = {}
        for row in edge_rows:
            rel = CallRelRecord(
                from_symbol_id=row["from_symbol_id"],
                to_symbol_id=row["to_symbol_id"],
                confidence=row["confidence"],
                method=row["method"],
                call_site_id=row["call_site_id"],
                evidence_id=row["evidence_id"],
            )
            outgoing.setdefault(rel.from_symbol_id, []).append(rel)
            incoming.setdefault(rel.to_symbol_id, []).append(rel)

        return cls(
            symbols_by_id=symbols_by_id,
            outgoing=outgoing,
            incoming=incoming,
        )


def _basename(path: str) -> str:
    return PurePosixPath(path).name


def _location_matches(symbol: SymbolRecord, location_file: str, start_line: int, symbol_name: str | None) -> bool:
    if symbol.start_line != start_line:
        return False
    if symbol.file_path == location_file:
        return symbol_name is None or symbol.name == symbol_name
    if _basename(symbol.file_path) == _basename(location_file):
        return symbol_name is None or symbol.name == symbol_name
    return False


def resolve_symbol_ref(snapshot: StructureSnapshot, ref: SymbolRef) -> str:
    """Resolve a SymbolRef against a loaded structure snapshot."""
    symbols = list(snapshot.symbols_by_id.values())

    if ref.qualified_name is not None:
        matches = [symbol for symbol in symbols if symbol.qualified_name == ref.qualified_name]
        if len(matches) == 1:
            return matches[0].symbol_id
        if len(matches) > 1:
            msg = f"Ambiguous qualified_name: {ref.qualified_name}"
            raise SymbolRefError(msg)

    if ref.package is not None and ref.location is not None and ref.location.symbol is not None:
        qualified = f"{ref.package}.{ref.location.symbol}"
        matches = [symbol for symbol in symbols if symbol.qualified_name == qualified]
        if len(matches) == 1:
            return matches[0].symbol_id

    if ref.location is not None:
        location = ref.location
        matches = [
            symbol
            for symbol in symbols
            if _location_matches(symbol, location.file, location.start_line, location.symbol)
        ]
        if len(matches) == 1:
            return matches[0].symbol_id
        if len(matches) > 1:
            msg = (
                f"Ambiguous location match for {location.file}:{location.start_line} "
                f"({location.symbol})"
            )
            raise SymbolRefError(msg)

    msg = "Could not resolve SymbolRef to a symbol in the graph index"
    raise SymbolRefError(msg)


def query_import_rels(
    session: Session,
    *,
    repo_id: int,
    index_run_id: int,
    file_path: str | None = None,
) -> list[ImportRelRecord]:
    """Return :IMPORTS edges for a repo snapshot, optionally filtered to one file."""
    if file_path is not None:
        match_clause = "MATCH (f:File {repo_id: $repo_id, path: $file_path})"
        params: dict[str, object] = {
            "repo_id": repo_id,
            "index_run_id": index_run_id,
            "file_path": file_path,
        }
    else:
        match_clause = "MATCH (f:File {repo_id: $repo_id})"
        params = {"repo_id": repo_id, "index_run_id": index_run_id}

    rows = session.run(
        f"""
        {match_clause}-[r:IMPORTS]->(p:Package)
        WHERE r.repo_id = $repo_id AND r.index_run_id = $index_run_id
        RETURN f.path AS file_path,
               f.language AS language,
               p.module_path AS module_path,
               r.edge_id AS edge_id,
               r.import_id AS import_id,
               r.alias AS alias,
               r.is_dot AS is_dot,
               r.is_blank AS is_blank,
               r.confidence AS confidence,
               r.method AS method
        ORDER BY f.path, p.module_path
        """,
        **params,
    ).data()

    return [
        ImportRelRecord(
            file_path=row["file_path"],
            module_path=row["module_path"],
            edge_id=row["edge_id"],
            import_id=row["import_id"],
            alias=row["alias"],
            is_dot=bool(row["is_dot"]),
            is_blank=bool(row["is_blank"]),
            confidence=row["confidence"],
            method=row["method"],
            language=row["language"],
        )
        for row in rows
    ]


def find_enclosing_symbol_id(snapshot: StructureSnapshot, *, file_path: str, line: int) -> str | None:
    """Return the symbol id whose span contains ``file_path:line``."""
    matches: list[SymbolRecord] = []
    for symbol in snapshot.symbols_by_id.values():
        if symbol.file_path != file_path and _basename(symbol.file_path) != _basename(file_path):
            continue
        end_line = symbol.end_line if symbol.end_line is not None else symbol.start_line
        if symbol.start_line <= line <= end_line:
            matches.append(symbol)
    if not matches:
        return None
    if len(matches) == 1:
        return matches[0].symbol_id
    return min(matches, key=lambda symbol: (symbol.end_line or symbol.start_line) - symbol.start_line).symbol_id


__all__ = [
    "CallRelRecord",
    "ImportRelRecord",
    "StructureSnapshot",
    "SymbolRecord",
    "find_enclosing_symbol_id",
    "query_import_rels",
    "resolve_symbol_ref",
]
