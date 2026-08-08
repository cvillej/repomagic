"""Go language stage implementations (tree-sitter parse, extract, resolve)."""

from repomagic.stages.go.extract import GoExtractor
from repomagic.stages.go.parse import GoParser
from repomagic.stages.go.pipeline import run_go_pipeline, run_same_file_pipeline
from repomagic.stages.go.resolve import GoResolver, SameFileResolver

__all__ = [
    "GoExtractor",
    "GoParser",
    "GoResolver",
    "SameFileResolver",
    "run_go_pipeline",
    "run_same_file_pipeline",
]
