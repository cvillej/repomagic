"""In-process opaque AST store backing ParseUnit.ast_ref handles."""

from __future__ import annotations

from dataclasses import dataclass

from tree_sitter import Tree


@dataclass(frozen=True)
class StoredAst:
    """Parsed tree plus source bytes for one ParseUnit."""

    tree: Tree
    source: bytes


class AstStore:
    """Maps parse_unit_id to tree-sitter Tree + source bytes."""

    def __init__(self) -> None:
        self._entries: dict[str, StoredAst] = {}

    def put(self, parse_unit_id: str, tree: Tree, source: bytes) -> None:
        self._entries[parse_unit_id] = StoredAst(tree=tree, source=source)

    def get(self, parse_unit_id: str) -> StoredAst:
        try:
            return self._entries[parse_unit_id]
        except KeyError as exc:
            msg = f"Unknown parse unit: {parse_unit_id}"
            raise KeyError(msg) from exc

    def clear(self) -> None:
        self._entries.clear()


# Module-level default store for v0 same-file pipeline.
DEFAULT_AST_STORE = AstStore()
