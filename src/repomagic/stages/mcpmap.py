"""Map Resolve IR to MCP Edge shapes — docs/MCP_TOOL_CONTRACT.md."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from repomagic.stages.ir import (
    CallSite,
    Confidence,
    Location,
    ResolutionMethod,
    ResolvedEdge,
    Symbol,
)


class Edge(BaseModel):
    """MCP structure-tool edge (v0)."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    from_: Location = Field(alias="from")
    to: Location
    confidence: Confidence
    method: ResolutionMethod
    call_site: Location | None = None


def to_mcp_edge(
    edge: ResolvedEdge,
    symbols_by_id: dict[str, Symbol],
    *,
    call_sites_by_id: dict[str, CallSite] | None = None,
) -> Edge:
    """Map a ResolvedEdge plus symbol lookup to an MCP Edge."""
    try:
        from_symbol = symbols_by_id[edge.from_symbol_id]
        to_symbol = symbols_by_id[edge.to_symbol_id]
    except KeyError as exc:
        msg = f"Missing symbol for edge mapping: {exc.args[0]}"
        raise KeyError(msg) from exc

    call_site_location: Location | None = None
    if call_sites_by_id is not None:
        call_site = call_sites_by_id.get(edge.call_site_id)
        if call_site is not None:
            call_site_location = call_site.location

    return Edge(
        from_=from_symbol.location,
        to=to_symbol.location,
        confidence=edge.confidence,
        method=edge.method,
        call_site=call_site_location,
    )
