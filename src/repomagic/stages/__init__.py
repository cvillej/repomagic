"""Parse → Extract → Resolve stage contracts and stubs (P3 scope 23)."""

from repomagic.stages.extract import Extractor
from repomagic.stages.ir import (
    CallSite,
    Confidence,
    EdgeEvidence,
    EntryCandidate,
    ExtractBundle,
    Import,
    Location,
    PackageRef,
    ParseUnit,
    ResolutionMethod,
    ResolvedEdge,
    ResolveResult,
    SinkCandidate,
    Symbol,
    UnresolvedCall,
    UnresolvedReason,
)
from repomagic.stages.mcpmap import Edge, to_mcp_edge
from repomagic.stages.parse import Parser
from repomagic.stages.resolve import Resolver
from repomagic.stages.stubs import StubExtractor, StubParser, StubResolver

__all__ = [
    "CallSite",
    "Confidence",
    "Edge",
    "EdgeEvidence",
    "EntryCandidate",
    "ExtractBundle",
    "Extractor",
    "Import",
    "Location",
    "PackageRef",
    "ParseUnit",
    "Parser",
    "ResolutionMethod",
    "ResolveResult",
    "ResolvedEdge",
    "Resolver",
    "SinkCandidate",
    "StubExtractor",
    "StubParser",
    "StubResolver",
    "Symbol",
    "UnresolvedCall",
    "UnresolvedReason",
    "to_mcp_edge",
]
