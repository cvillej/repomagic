"""Zoekt search client, indexing, and MCP query helpers."""

from repomagic.zoekt.client import ZoektClient, create_zoekt_client
from repomagic.zoekt.index import IndexResult, index_repo, zoekt_repo_name
from repomagic.zoekt.queries import query_read_chunk, query_search, repo_is_indexed

__all__ = [
    "ZoektClient",
    "create_zoekt_client",
    "IndexResult",
    "index_repo",
    "query_read_chunk",
    "query_search",
    "repo_is_indexed",
    "zoekt_repo_name",
]
