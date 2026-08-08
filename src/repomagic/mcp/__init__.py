"""MCP tool I/O contracts — docs/MCP_TOOL_CONTRACT.md, docs/INVENTORY_MCP_CONTRACT.md, docs/ZOEKT_MCP_CONTRACT.md."""

from repomagic.mcp.contract import (
    CalleesRequest,
    CallersRequest,
    EdgesResult,
    PathItem,
    PathRequest,
    PathResult,
    SinkLabel,
    SymbolRef,
    UnresolvedItem,
)
from repomagic.mcp.inventory_contract import (
    FileEntry,
    FindSymbolRequest,
    FindSymbolResult,
    GeneratedField,
    GeneratedProvenance,
    IndexStatus,
    LanguageCount,
    ListFilesRequest,
    ListFilesResult,
    RepoInfoRequest,
    RepoInfoResult,
    SymbolMatch,
)

from repomagic.mcp.zoekt_contract import (
    ReadChunkRequest,
    ReadChunkResult,
    SearchHit,
    SearchRequest,
    SearchResult,
)

__all__ = [
    "CalleesRequest",
    "CallersRequest",
    "EdgesResult",
    "FileEntry",
    "FindSymbolRequest",
    "FindSymbolResult",
    "GeneratedField",
    "GeneratedProvenance",
    "IndexStatus",
    "LanguageCount",
    "ListFilesRequest",
    "ListFilesResult",
    "PathItem",
    "PathRequest",
    "PathResult",
    "ReadChunkRequest",
    "ReadChunkResult",
    "RepoInfoRequest",
    "RepoInfoResult",
    "SearchHit",
    "SearchRequest",
    "SearchResult",
    "SinkLabel",
    "SymbolMatch",
    "SymbolRef",
    "UnresolvedItem",
]
