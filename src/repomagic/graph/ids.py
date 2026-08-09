"""Deterministic graph identifiers per docs/GRAPH_SCHEMA.md."""

from __future__ import annotations


def make_edge_id(
    repo_id: int,
    index_run_id: int,
    from_symbol_id: str,
    to_symbol_id: str,
    call_site_id: str,
) -> str:
    """Return deterministic edge id for a resolved call edge within an index run."""
    return (
        f"edge:{repo_id}:{index_run_id}:{from_symbol_id}:{to_symbol_id}:{call_site_id}"
    )


def make_imports_edge_id(
    repo_id: int,
    index_run_id: int,
    import_id: str,
) -> str:
    """Return deterministic edge id for an import declaration within an index run."""
    return f"imports:{repo_id}:{index_run_id}:{import_id}"
