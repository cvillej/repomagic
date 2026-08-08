"""Graph query layer — path, callers, callees over in-memory indexes."""

from repomagic.query.graph import GraphIndex
from repomagic.query.loader import collect_go_files, collect_python_files, load_graph_index
from repomagic.query.neighbors import query_callees, query_callers
from repomagic.query.path import query_path
from repomagic.query.symbols import SymbolRefError, resolve_symbol_ref

__all__ = [
    "GraphIndex",
    "SymbolRefError",
    "collect_go_files",
    "collect_python_files",
    "load_graph_index",
    "query_callees",
    "query_callers",
    "query_path",
    "resolve_symbol_ref",
]
