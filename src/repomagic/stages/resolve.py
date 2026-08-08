"""Resolve stage contract."""

from __future__ import annotations

from typing import Protocol

from repomagic.stages.ir import ExtractBundle, ResolveResult


class Resolver(Protocol):
    """Resolve(bundle) → ResolveResult."""

    def resolve(self, bundle: ExtractBundle) -> ResolveResult:
        """Multi-pass edge construction with confidence and resolution method."""
        ...
