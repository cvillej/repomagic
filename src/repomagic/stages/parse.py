"""Parse stage contract."""

from __future__ import annotations

from typing import Protocol

from repomagic.stages.ir import ParseUnit


class Parser(Protocol):
    """Parse(file_path, source) → ParseUnit."""

    def parse(self, file_path: str, source: bytes) -> ParseUnit:
        """Produce an opaque ParseUnit from source bytes."""
        ...
