"""MCP structure-tool request/response models — docs/MCP_TOOL_CONTRACT.md."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from repomagic.stages.ir import Confidence, Location, ResolutionMethod, SinkKind
from repomagic.stages.mcpmap import Edge


class SymbolRef(BaseModel):
    """Symbol handle for MCP tool arguments."""

    model_config = ConfigDict(extra="forbid")

    location: Location | None = Field(
        default=None,
        description="Source span identifying the symbol (file + line).",
    )
    qualified_name: str | None = Field(
        default=None,
        description="Fully qualified symbol name when location alone is ambiguous.",
    )
    package: str | None = Field(
        default=None,
        description="Declaring package/module path when resolving by name.",
    )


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

    repo: str = Field(description="Repo handle (local path, suite id, or fixture key).")
    entry: SymbolRef = Field(description="Entry symbol to trace from.")
    toward: list[str] | None = Field(
        default=None,
        description="Optional sink kind filters (e.g. db, config).",
    )
    include_hypotheses: bool = Field(
        default=False,
        description="Include hypothesis-confidence edges when true.",
    )
    max_hops: int = Field(default=32, description="Maximum hops per path.")
    max_paths: int = Field(default=10, description="Maximum paths returned.")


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

    repo: str = Field(description="Repo handle (local path, suite id, or fixture key).")
    symbol: SymbolRef = Field(description="Target symbol whose callers are listed.")
    min_confidence: Confidence = Field(
        default=Confidence.CONFIDENT,
        description="Minimum edge confidence: confident or hypothesis.",
    )
    limit: int = Field(default=50, description="Maximum edges returned.")


class CalleesRequest(BaseModel):
    """Arguments for the MCP `callees` tool."""

    model_config = ConfigDict(extra="forbid")

    repo: str = Field(description="Repo handle (local path, suite id, or fixture key).")
    symbol: SymbolRef = Field(description="Target symbol whose callees are listed.")
    min_confidence: Confidence = Field(
        default=Confidence.CONFIDENT,
        description="Minimum edge confidence: confident or hypothesis.",
    )
    limit: int = Field(default=50, description="Maximum edges returned.")


class EdgesResult(BaseModel):
    """Result from the MCP `callers` / `callees` tools."""

    model_config = ConfigDict(extra="forbid")

    edges: list[Edge] = Field(default_factory=list)
    unresolved: list[UnresolvedItem] = Field(default_factory=list)
