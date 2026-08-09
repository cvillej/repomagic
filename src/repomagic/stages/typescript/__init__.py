"""TypeScript/JavaScript language pack (P19)."""

from repomagic.stages.typescript.extract import TypeScriptExtractor
from repomagic.stages.typescript.parse import TypeScriptParser
from repomagic.stages.typescript.pipeline import run_typescript_pipeline
from repomagic.stages.typescript.resolve import TypeScriptResolver

__all__ = [
    "TypeScriptExtractor",
    "TypeScriptParser",
    "TypeScriptResolver",
    "run_typescript_pipeline",
]
