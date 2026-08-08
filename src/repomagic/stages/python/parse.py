"""Python Parse stage — tree-sitter."""

from __future__ import annotations

import hashlib

import tree_sitter_python as tspython
from tree_sitter import Language, Parser

from repomagic.stages.ir import ParseUnit
from repomagic.stages.python.ast_store import DEFAULT_AST_STORE, AstStore

_PYTHON_LANGUAGE = Language(tspython.language())
_PYTHON_PARSER = Parser(_PYTHON_LANGUAGE)


class PythonParser:
    """Parse Python source bytes into opaque ParseUnit handles."""

    def __init__(self, ast_store: AstStore | None = None) -> None:
        self._ast_store = ast_store if ast_store is not None else DEFAULT_AST_STORE

    def parse(self, file_path: str, source: bytes) -> ParseUnit:
        content_hash = hashlib.sha256(source).hexdigest()
        parse_unit_id = f"pu:{file_path}"
        ast_ref = f"internal://ast/{parse_unit_id}"

        tree = _PYTHON_PARSER.parse(source)
        self._ast_store.put(parse_unit_id, tree, source)

        return ParseUnit(
            file=file_path,
            language="python",
            parse_unit_id=parse_unit_id,
            content_hash=content_hash,
            ast_ref=ast_ref,
        )
