"""Parse → Extract → Resolve stage contracts and pipelines (P3+)."""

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
from repomagic.stages.go import GoExtractor, GoParser, GoResolver, SameFileResolver, run_go_pipeline, run_same_file_pipeline
from repomagic.stages.java import JavaExtractor, JavaParser, JavaResolver, run_java_pipeline
from repomagic.stages.python import PythonExtractor, PythonParser, PythonResolver, run_python_pipeline
from repomagic.stages.typescript import (
    TypeScriptExtractor,
    TypeScriptParser,
    TypeScriptResolver,
    run_typescript_pipeline,
)

__all__ = [
    "CallSite",
    "Confidence",
    "Edge",
    "EdgeEvidence",
    "EntryCandidate",
    "ExtractBundle",
    "Extractor",
    "GoExtractor",
    "GoParser",
    "Import",
    "Location",
    "PackageRef",
    "ParseUnit",
    "Parser",
    "PythonExtractor",
    "PythonParser",
    "PythonResolver",
    "ResolutionMethod",
    "ResolveResult",
    "ResolvedEdge",
    "Resolver",
    "GoResolver",
    "JavaExtractor",
    "JavaParser",
    "JavaResolver",
    "SameFileResolver",
    "SinkCandidate",
    "Symbol",
    "UnresolvedCall",
    "UnresolvedReason",
    "to_mcp_edge",
    "run_go_pipeline",
    "run_java_pipeline",
    "run_python_pipeline",
    "run_typescript_pipeline",
    "run_same_file_pipeline",
    "TypeScriptExtractor",
    "TypeScriptParser",
    "TypeScriptResolver",
]
