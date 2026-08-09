"""MCP inventory-tool request/response models — docs/INVENTORY_MCP_CONTRACT.md."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from repomagic.stages.ir import Location, SymbolKind


class IndexStatus(StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class GeneratedProvenance(StrEnum):
    GENERATED = "generated"


class LanguageCount(BaseModel):
    """Per-language file count in a repo."""

    model_config = ConfigDict(extra="forbid")

    language: str
    file_count: int


class GeneratedField(BaseModel):
    """Text that is not a pipeline fact — must carry provenance."""

    model_config = ConfigDict(extra="forbid")

    text: str
    provenance: GeneratedProvenance = GeneratedProvenance.GENERATED


class FileEntry(BaseModel):
    """One indexed file row."""

    model_config = ConfigDict(extra="forbid")

    path: str
    language: str
    size_bytes: int


class SymbolMatch(BaseModel):
    """Symbol location fact joined to file path."""

    model_config = ConfigDict(extra="forbid")

    location: Location
    name: str
    kind: SymbolKind
    qualified_name: str | None = None
    package_path: str | None = None


class RepoInfoRequest(BaseModel):
    """Arguments for the MCP `repo_info` tool."""

    model_config = ConfigDict(extra="forbid")

    repo: str = Field(description="Repo handle (local path, suite id, or fixture key).")


class RepoInfoResult(BaseModel):
    """Result from the MCP `repo_info` tool."""

    model_config = ConfigDict(extra="forbid")

    found: bool
    local_path: str | None = None
    remote_url: str | None = None
    last_indexed_at: str | None = None
    index_status: IndexStatus | None = None
    file_count: int | None = None
    languages: list[LanguageCount] = Field(default_factory=list)
    summary: GeneratedField | None = None


class ListFilesRequest(BaseModel):
    """Arguments for the MCP `list_files` tool."""

    model_config = ConfigDict(extra="forbid")

    repo: str = Field(description="Repo handle (local path, suite id, or fixture key).")
    path_prefix: str = Field(description="Repo-relative file path prefix to filter by.")
    limit: int = Field(default=200, description="Maximum files returned.")


class ListFilesResult(BaseModel):
    """Result from the MCP `list_files` tool."""

    model_config = ConfigDict(extra="forbid")

    found: bool
    files: list[FileEntry] = Field(default_factory=list)


class FindSymbolRequest(BaseModel):
    """Arguments for the MCP `find_symbol` tool."""

    model_config = ConfigDict(extra="forbid")

    repo: str = Field(description="Repo handle (local path, suite id, or fixture key).")
    name: str = Field(description="Short symbol name (exact match).")
    kinds: list[SymbolKind] | None = Field(
        default=None,
        description="Optional symbol kind filter; omit for all kinds.",
    )
    limit: int = Field(default=50, description="Maximum matches returned.")


class FindSymbolResult(BaseModel):
    """Result from the MCP `find_symbol` tool."""

    model_config = ConfigDict(extra="forbid")

    found: bool
    matches: list[SymbolMatch] = Field(default_factory=list)


class ImportEntry(BaseModel):
    """One import declaration joined to its importing file path."""

    model_config = ConfigDict(extra="forbid")

    file: str
    imported_path: str
    alias: str | None = None
    is_dot: bool
    is_blank: bool
    start_line: int
    end_line: int | None = None


class ListImportsRequest(BaseModel):
    """Arguments for the MCP `list_imports` tool."""

    model_config = ConfigDict(extra="forbid")

    repo: str = Field(description="Repo handle (local path, suite id, or fixture key).")
    path_prefix: str = Field(
        default="",
        description="Repo-relative file path prefix for importing files.",
    )
    limit: int = Field(default=200, description="Maximum import rows returned.")


class ListImportsResult(BaseModel):
    """Result from the MCP `list_imports` tool."""

    model_config = ConfigDict(extra="forbid")

    found: bool
    imports: list[ImportEntry] = Field(default_factory=list)


class IndexRunEntry(BaseModel):
    """One index-run history row."""

    model_config = ConfigDict(extra="forbid")

    id: int
    status: IndexStatus
    started_at: str
    finished_at: str | None = None
    error_message: str | None = None
    is_current: bool


class ListIndexRunsRequest(BaseModel):
    """Arguments for the MCP `list_index_runs` tool."""

    model_config = ConfigDict(extra="forbid")

    repo: str = Field(description="Repo handle (local path, suite id, or fixture key).")
    status: IndexStatus | None = Field(
        default=None,
        description="Optional filter by index run status.",
    )
    limit: int = Field(default=50, description="Maximum runs returned.")


class ListIndexRunsResult(BaseModel):
    """Result from the MCP `list_index_runs` tool."""

    model_config = ConfigDict(extra="forbid")

    found: bool
    runs: list[IndexRunEntry] = Field(default_factory=list)
