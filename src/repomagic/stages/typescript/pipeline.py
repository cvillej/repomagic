"""TypeScript/JavaScript pipeline helpers for tests and eval."""

from __future__ import annotations

from repomagic.stages.go.ast_store import AstStore
from repomagic.stages.ir import ExtractBundle, ParseUnit, ResolveResult
from repomagic.stages.typescript.extract import TypeScriptExtractor
from repomagic.stages.typescript.parse import TypeScriptParser
from repomagic.stages.typescript.resolve import TypeScriptResolver


def run_typescript_pipeline(
    repo_key: str,
    typescript_files: list[tuple[str, bytes]],
    *,
    ast_store: AstStore | None = None,
) -> tuple[list[ParseUnit], ExtractBundle, ResolveResult]:
    """Parse, extract, and resolve a batch of TS/JS source files."""
    store = ast_store if ast_store is not None else AstStore()
    parser = TypeScriptParser(ast_store=store)
    extractor = TypeScriptExtractor(repo_key=repo_key, ast_store=store)
    resolver = TypeScriptResolver()

    parse_units = [parser.parse(file_path, source) for file_path, source in typescript_files]
    bundle = extractor.extract(parse_units)
    result = resolver.resolve(bundle)
    return parse_units, bundle, result
