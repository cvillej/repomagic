"""MCP Zoekt search-tool request/response models — docs/ZOEKT_MCP_CONTRACT.md."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from repomagic.stages.ir import Location


class SearchHit(BaseModel):
    """Single lexical match from Zoekt — location + snippet, not a structural claim."""

    model_config = ConfigDict(extra="forbid")

    location: Location
    snippet: str
    score: float | None = None


class SearchRequest(BaseModel):
    """Arguments for the MCP `search` tool."""

    model_config = ConfigDict(extra="forbid")

    repo: str = Field(description="Repo handle (local path, suite id, or fixture key).")
    query: str = Field(description="Zoekt query string.")
    limit: int = Field(default=50, description="Maximum hits returned.")
    case_sensitive: bool = Field(default=False, description="Case-sensitive search when true.")


class SearchResult(BaseModel):
    """Result from the MCP `search` tool."""

    model_config = ConfigDict(extra="forbid")

    found: bool
    hits: list[SearchHit] = Field(default_factory=list)
    error: str | None = None
    """Machine-readable failure: repo_not_found, not_indexed, zoekt_unavailable, zoekt_request_failed."""


class ReadChunkRequest(BaseModel):
    """Arguments for the MCP `read_chunk` tool."""

    model_config = ConfigDict(extra="forbid")

    repo: str = Field(description="Repo handle (local path, suite id, or fixture key).")
    file: str = Field(description="Repo-relative file path.")
    start_line: int = Field(description="1-based start line for the chunk.")
    end_line: int | None = Field(
        default=None,
        description="1-based end line (inclusive); omit for single-line read.",
    )
    context_lines: int = Field(default=5, description="Extra context lines around the span.")
    max_bytes: int = Field(default=16384, description="Maximum bytes of content returned.")


class ReadChunkResult(BaseModel):
    """Result from the MCP `read_chunk` tool."""

    model_config = ConfigDict(extra="forbid")

    found: bool
    location: Location | None = None
    content: str | None = None
    truncated: bool | None = None
    error: str | None = None
    """Machine-readable failure: repo_not_found, file_not_found."""
