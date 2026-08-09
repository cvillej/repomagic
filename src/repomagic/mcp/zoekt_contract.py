"""MCP Zoekt search-tool request/response models — docs/ZOEKT_MCP_CONTRACT.md."""

from __future__ import annotations

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from repomagic.stages.ir import Location


class SearchHit(BaseModel):
    """Single lexical match from Zoekt — location + snippet, not a structural claim."""

    model_config = ConfigDict(extra="forbid")

    repo: str = Field(description="Repo handle for this hit; pass to read_chunk.")
    revision: str | None = Field(
        default=None,
        description="Git revision for this hit; pass to read_chunk for revision-consistent reads.",
    )
    location: Location
    snippet: str
    score: float | None = None


class SearchRequest(BaseModel):
    """Arguments for the MCP `search` tool."""

    model_config = ConfigDict(extra="forbid")

    repo: str | None = Field(
        default=None,
        description="Single repo handle (local path, suite id, or fixture key).",
    )
    repos: list[str] | None = Field(
        default=None,
        description="Multiple repo handles to search in one call.",
    )
    query: str = Field(description="Zoekt query string.")
    limit: int = Field(default=50, description="Maximum hits returned.")
    case_sensitive: bool = Field(default=False, description="Case-sensitive search when true.")
    revision: str | None = Field(
        default=None,
        description=(
            "Git revision (SHA or ref) to search. Omit to use the revision indexed "
            "for this repo (HEAD at index time for git-backed indexes)."
        ),
    )

    @model_validator(mode="after")
    def _validate_repo_selector(self) -> Self:
        has_repo = self.repo is not None and self.repo.strip() != ""
        has_repos = self.repos is not None and len(self.repos) > 0
        if has_repo and has_repos:
            msg = "Provide exactly one of repo or repos, not both."
            raise ValueError(msg)
        if not has_repo and not has_repos:
            msg = "Provide exactly one of repo or repos."
            raise ValueError(msg)
        if has_repos:
            assert self.repos is not None
            for entry in self.repos:
                if not entry or not entry.strip():
                    msg = "repos entries must be non-empty strings."
                    raise ValueError(msg)
        return self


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
    revision: str | None = Field(
        default=None,
        description=(
            "Git revision (SHA or ref) to read. Omit to use the indexed revision "
            "when the repo was git-indexed; otherwise reads the working tree."
        ),
    )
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
