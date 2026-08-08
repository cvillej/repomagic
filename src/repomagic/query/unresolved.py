"""Map Resolve IR unresolved calls to MCP UnresolvedItem."""

from __future__ import annotations

from repomagic.mcp.contract import UnresolvedItem
from repomagic.stages.ir import CallSite, ResolutionMethod, UnresolvedCall


def to_unresolved_item(unresolved: UnresolvedCall, call_site: CallSite) -> UnresolvedItem:
    """Convert Resolve IR unresolved call to MCP contract shape."""
    return UnresolvedItem(
        call_site=call_site.location,
        reason=unresolved.reason.value,
        method=ResolutionMethod.UNRESOLVED,
        note=unresolved.note,
    )
