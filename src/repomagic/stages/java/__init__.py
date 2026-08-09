"""Java language stage implementations (tree-sitter parse, extract, resolve)."""

from repomagic.stages.java.extract import JavaExtractor
from repomagic.stages.java.parse import JavaParser
from repomagic.stages.java.pipeline import run_java_pipeline
from repomagic.stages.java.resolve import JavaResolver

__all__ = [
    "JavaExtractor",
    "JavaParser",
    "JavaResolver",
    "run_java_pipeline",
]
