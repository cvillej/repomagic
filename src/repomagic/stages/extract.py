"""Extract stage contract."""

from __future__ import annotations

from typing import Protocol

from repomagic.stages.ir import ExtractBundle, ParseUnit


class Extractor(Protocol):
    """Extract(parse_units[]) → ExtractBundle."""

    def extract(self, parse_units: list[ParseUnit]) -> ExtractBundle:
        """Walk parsed files and emit symbols, imports, call sites, and candidates."""
        ...
