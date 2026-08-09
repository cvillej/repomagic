"""Java DI wiring — minimal stub until Spring scope 954."""

from __future__ import annotations

from repomagic.stages.ir import DependencyBinding, ExtractBundle, ParseUnit


def build_dependency_bindings(
    _repo_key: str,
    _parse_units: list[ParseUnit],
    _bundle: ExtractBundle,
) -> list[DependencyBinding]:
    return []
