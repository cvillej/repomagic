"""Unimplemented stage stubs — replaced in later P3 build scopes."""

from __future__ import annotations

from repomagic.stages.extract import Extractor
from repomagic.stages.ir import ExtractBundle, ParseUnit, ResolveResult
from repomagic.stages.parse import Parser
from repomagic.stages.resolve import Resolver


class StubParser:
    """Placeholder parser; real tree-sitter parse lands in scope 18+."""

    def parse(self, file_path: str, source: bytes) -> ParseUnit:
        raise NotImplementedError("StubParser.parse is not implemented")


class StubExtractor:
    """Placeholder extractor; real AST walk lands in scope 18+."""

    def extract(self, parse_units: list[ParseUnit]) -> ExtractBundle:
        raise NotImplementedError("StubExtractor.extract is not implemented")


class StubResolver:
    """Placeholder resolver; same-file and import-aware resolve land in scope 18+."""

    def resolve(self, bundle: ExtractBundle) -> ResolveResult:
        raise NotImplementedError("StubResolver.resolve is not implemented")


def assert_stub_protocols() -> None:
    """Type-check helpers: stubs satisfy stage protocols."""
    _parser: Parser = StubParser()
    _extractor: Extractor = StubExtractor()
    _resolver: Resolver = StubResolver()
    del _parser, _extractor, _resolver
