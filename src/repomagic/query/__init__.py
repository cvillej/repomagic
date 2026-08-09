"""Graph query layer — in-memory indexes and Neo4j-backed store queries."""

from repomagic.query.context import QueryContext, RepoContextError, resolve_query_context
from repomagic.query.graph import GraphIndex
from repomagic.query.loader import collect_go_files, collect_java_files, collect_python_files, load_graph_index
from repomagic.query.neighbors import query_callees, query_callers
from repomagic.query.path import query_path
from repomagic.query.errors import SymbolRefError
from repomagic.query.symbols import resolve_symbol_ref

__all__ = [
    "GraphIndex",
    "QueryContext",
    "RepoContextError",
    "SymbolRefError",
    "collect_go_files",
    "collect_java_files",
    "collect_python_files",
    "load_graph_index",
    "query_callees",
    "query_callers",
    "query_path",
    "resolve_query_context",
    "resolve_symbol_ref",
]
