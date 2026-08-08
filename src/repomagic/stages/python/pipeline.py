"""Python pipeline helpers for tests and eval."""

from __future__ import annotations

from repomagic.stages.go.ast_store import AstStore
from repomagic.stages.ir import ExtractBundle, ParseUnit, ResolveResult
from repomagic.stages.python.extract import PythonExtractor
from repomagic.stages.python.parse import PythonParser
from repomagic.stages.python.resolve import PythonResolver


def run_python_pipeline(
    repo_key: str,
    py_files: list[tuple[str, bytes]],
    *,
    ast_store: AstStore | None = None,
) -> tuple[list[ParseUnit], ExtractBundle, ResolveResult]:
    """Parse, extract, and resolve a batch of Python source files."""
    store = ast_store if ast_store is not None else AstStore()
    parser = PythonParser(ast_store=store)
    extractor = PythonExtractor(repo_key=repo_key, ast_store=store)
    resolver = PythonResolver()

    parse_units = [parser.parse(file_path, source) for file_path, source in py_files]
    bundle = extractor.extract(parse_units)
    result = resolver.resolve(bundle)
    return parse_units, bundle, result
