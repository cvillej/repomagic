"""Stage IR types — mirrors docs/STAGE_IR.md and docs/ENTRY_SINK_DISCOVERY.md."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Confidence(StrEnum):
    CONFIDENT = "confident"
    HYPOTHESIS = "hypothesis"


class ResolutionMethod(StrEnum):
    SAME_FILE_AST = "same_file_ast"
    IMPORT_RESOLVED = "import_resolved"
    NAME_HEURISTIC = "name_heuristic"
    UNRESOLVED = "unresolved"


class SymbolKind(StrEnum):
    FUNC = "func"
    METHOD = "method"
    TYPE = "type"
    VAR = "var"
    CONST = "const"
    OTHER = "other"


class UnresolvedReason(StrEnum):
    NO_CANDIDATE = "no_candidate"
    AMBIGUOUS = "ambiguous"
    FRAMEWORK_OPAQUE = "framework_opaque"
    OTHER = "other"


class EntryKind(StrEnum):
    HTTP_HANDLER = "http_handler"
    FUNCTION = "function"


class SinkKind(StrEnum):
    DB = "db"
    CONFIG = "config"


class Location(BaseModel):
    """Shared source span — matches MCP Location."""

    model_config = ConfigDict(extra="forbid")

    file: str
    start_line: int
    end_line: int | None = None
    symbol: str | None = None


class ParseUnit(BaseModel):
    """Opaque parse handle from Parse to Extract."""

    model_config = ConfigDict(extra="forbid")

    file: str
    language: str
    parse_unit_id: str
    content_hash: str
    ast_ref: str


class PackageRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    module_path: str | None = None
    file: str


class Symbol(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    kind: SymbolKind
    name: str
    qualified_name: str | None = None
    package_id: str
    location: Location
    receiver: str | None = None
    parent_symbol_id: str | None = None


class Import(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    file: str
    imported_path: str
    alias: str | None = None
    is_dot: bool
    is_blank: bool
    location: Location


class CallSite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    file: str
    location: Location
    enclosing_symbol_id: str
    callee_name: str
    selector_parts: list[str] | None = None
    receiver_expr: str | None = None
    argument_count: int | None = None
    unresolved_placeholder: bool = True


class EntryCandidate(BaseModel):
    """Entry candidate per ENTRY_SINK_DISCOVERY with STAGE_IR symbol_id link."""

    model_config = ConfigDict(extra="forbid")

    symbol_id: str
    kind: EntryKind
    location: Location
    heuristic: str
    discovery_confidence: Confidence
    route_hint: str | None = None
    call_site_id: str | None = None


class SinkCandidate(BaseModel):
    """Sink candidate per ENTRY_SINK_DISCOVERY with STAGE_IR symbol_id link."""

    model_config = ConfigDict(extra="forbid")

    symbol_id: str
    kind: SinkKind
    location: Location
    heuristic: str
    discovery_confidence: Confidence
    operation_hint: str | None = None
    call_site_id: str | None = None


class FieldBindingEvidence(BaseModel):
    """Provenance for a constructor-wiring field binding."""

    model_config = ConfigDict(extra="forbid")

    constructor_symbol_id: str
    wiring_call_site_id: str | None = None
    import_id: str | None = None
    note: str


class FieldBinding(BaseModel):
    """Interface field bound to a concrete type via New* / wiring proof."""

    model_config = ConfigDict(extra="forbid")

    owner_package_id: str
    owner_type: str
    field_name: str
    concrete_package_id: str
    concrete_type: str
    is_pointer: bool
    evidence: FieldBindingEvidence


class ConstructorFieldMap(BaseModel):
    """Maps a New* constructor parameter to an owner struct field."""

    model_config = ConfigDict(extra="forbid")

    constructor_symbol_id: str
    owner_package_id: str
    owner_type: str
    field_name: str
    param_index: int
    declared_field_type: str


class DependencyBinding(BaseModel):
    """FastAPI Depends / Annotated parameter bound to a dependency function."""

    model_config = ConfigDict(extra="forbid")

    handler_symbol_id: str
    param_name: str
    dependency_symbol_id: str
    heuristic: str = "fastapi_depends_annotated"
    note: str


class ExtractBundle(BaseModel):
    model_config = ConfigDict(extra="forbid")

    repo_key: str
    packages: list[PackageRef]
    symbols: list[Symbol]
    imports: list[Import]
    call_sites: list[CallSite]
    entry_candidates: list[EntryCandidate] = Field(default_factory=list)
    sink_candidates: list[SinkCandidate] = Field(default_factory=list)
    field_bindings: list[FieldBinding] = Field(default_factory=list)
    dependency_bindings: list[DependencyBinding] = Field(default_factory=list)


class EdgeEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    call_site_id: str
    import_id: str | None = None
    note: str | None = None


class ResolvedEdge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    from_symbol_id: str
    to_symbol_id: str
    call_site_id: str
    confidence: Confidence
    method: ResolutionMethod
    evidence: EdgeEvidence


class UnresolvedCall(BaseModel):
    model_config = ConfigDict(extra="forbid")

    call_site_id: str
    reason: UnresolvedReason
    candidates_considered: int | None = None
    note: str | None = None


class ResolveResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    edges: list[ResolvedEdge]
    unresolved: list[UnresolvedCall] = Field(default_factory=list)


# Literal aliases for type hints in protocols
LanguageId = Literal["go", "python", "java", "typescript"]
