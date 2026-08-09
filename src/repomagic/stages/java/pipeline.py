"""Java pipeline helpers for tests and eval."""

from __future__ import annotations

from repomagic.stages.go.ast_store import AstStore
from repomagic.stages.ir import ExtractBundle, ParseUnit, ResolveResult
from repomagic.stages.java.extract import JavaExtractor
from repomagic.stages.java.parse import JavaParser
from repomagic.stages.java.resolve import JavaResolver


def run_java_pipeline(
    repo_key: str,
    java_files: list[tuple[str, bytes]],
    *,
    ast_store: AstStore | None = None,
) -> tuple[list[ParseUnit], ExtractBundle, ResolveResult]:
    """Parse, extract, and resolve a batch of Java source files."""
    store = ast_store if ast_store is not None else AstStore()
    parser = JavaParser(ast_store=store)
    extractor = JavaExtractor(repo_key=repo_key, ast_store=store)
    resolver = JavaResolver()

    parse_units = [parser.parse(file_path, source) for file_path, source in java_files]
    bundle = extractor.extract(parse_units)
    result = resolver.resolve(bundle)
    return parse_units, bundle, result
