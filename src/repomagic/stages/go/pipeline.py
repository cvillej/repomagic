"""Go pipeline helpers for tests and eval."""

from __future__ import annotations

from repomagic.stages.go.ast_store import AstStore
from repomagic.stages.go.extract import GoExtractor
from repomagic.stages.go.parse import GoParser
from repomagic.stages.go.resolve import GoResolver
from repomagic.stages.ir import ExtractBundle, ParseUnit, ResolveResult


def run_go_pipeline(
    repo_key: str,
    go_files: list[tuple[str, bytes]],
    *,
    ast_store: AstStore | None = None,
) -> tuple[list[ParseUnit], ExtractBundle, ResolveResult]:
    """Parse, extract, and resolve a batch of Go source files."""
    store = ast_store if ast_store is not None else AstStore()
    parser = GoParser(ast_store=store)
    extractor = GoExtractor(repo_key=repo_key, ast_store=store)
    resolver = GoResolver()

    parse_units = [parser.parse(file_path, source) for file_path, source in go_files]
    bundle = extractor.extract(parse_units)
    result = resolver.resolve(bundle)
    return parse_units, bundle, result


def run_same_file_pipeline(
    repo_key: str,
    go_files: list[tuple[str, bytes]],
    *,
    ast_store: AstStore | None = None,
) -> tuple[list[ParseUnit], ExtractBundle, ResolveResult]:
    """Backward-compatible alias for run_go_pipeline."""
    return run_go_pipeline(repo_key, go_files, ast_store=ast_store)
