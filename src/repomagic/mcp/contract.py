"""MCP structure-tool request/response models — docs/MCP_TOOL_CONTRACT.md."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from repomagic.stages.ir import Confidence, Location, ResolutionMethod, SinkKind
from repomagic.stages.mcpmap import Edge


class SymbolRef(BaseModel):
    """Symbol handle for MCP tool arguments."""

    model_config = ConfigDict(extra="forbid")

    location: Location | None = None
    qualified_name: str | None = None
    package: str | None = None


class SinkLabel(BaseModel):
    """Terminal sink label in path results."""

    model_config = ConfigDict(extra="forbid")

    kind: SinkKind
    location: Location


class UnresolvedItem(BaseModel):
    """First-class unresolved call site on a considered path."""

    model_config = ConfigDict(extra="forbid")

    call_site: Location
    reason: str
    method: ResolutionMethod = ResolutionMethod.UNRESOLVED
    note: str | None = None


class PathRequest(BaseModel):
    """Arguments for the MCP `path` tool."""

    model_config = ConfigDict(extra="forbid")

    repo: str
    entry: SymbolRef
    toward: list[str] | None = None
    include_hypotheses: bool = False
    max_hops: int = 32
    max_paths: int = 10


class PathItem(BaseModel):
    """One traced path from entry toward a sink."""

    model_config = ConfigDict(extra="forbid")

    hops: list[Edge]
    sink: SinkLabel | None = None


class PathResult(BaseModel):
    """Result from the MCP `path` tool."""

    model_config = ConfigDict(extra="forbid")

    paths: list[PathItem] = Field(default_factory=list)
    unresolved: list[UnresolvedItem] = Field(default_factory=list)


class CallersRequest(BaseModel):
    """Arguments for the MCP `callers` tool."""

    model_config = ConfigDict(extra="forbid")

    repo: str
    symbol: SymbolRef
    min_confidence: Confidence = Confidence.CONFIDENT
    limit: int = 50


class CalleesRequest(BaseModel):
    """Arguments for the MCP `callees` tool."""

    model_config = ConfigDict(extra="forbid")

    repo: str
    symbol: SymbolRef
    min_confidence: Confidence = Confidence.CONFIDENT
    limit: int = 50


class EdgesResult(BaseModel):
    """Result from the MCP `callers` / `callees` tools."""

    model_config = ConfigDict(extra="forbid")

    edges: list[Edge] = Field(default_factory=list)
    unresolved: list[UnresolvedItem] = Field(default_factory=list)
