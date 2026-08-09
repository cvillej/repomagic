"""TypeScript/JavaScript import wiring — v0 relies on import-aware resolve."""

from __future__ import annotations

from repomagic.stages.ir import ExtractBundle, FieldBinding, ParseUnit


def build_import_bindings(
    _repo_key: str,
    _parse_units: list[ParseUnit],
    _bundle: ExtractBundle,
) -> list[FieldBinding]:
    """TS/JS v0: no FieldBinding wiring; import resolve covers Express paths."""
    return []
