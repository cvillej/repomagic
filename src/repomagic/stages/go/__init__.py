"""Go language stage implementations (tree-sitter parse, extract, same-file resolve)."""

from repomagic.stages.go.extract import GoExtractor
from repomagic.stages.go.parse import GoParser
from repomagic.stages.go.pipeline import run_same_file_pipeline
from repomagic.stages.go.resolve import SameFileResolver

__all__ = [
    "GoExtractor",
    "GoParser",
    "SameFileResolver",
    "run_same_file_pipeline",
]
