"""Resolve MCP SymbolRef handles to graph symbol ids."""

from __future__ import annotations

from pathlib import PurePosixPath

from repomagic.mcp.contract import SymbolRef
from repomagic.query.graph import GraphIndex
from repomagic.stages.ir import Symbol


class SymbolRefError(ValueError):
    """Raised when a SymbolRef cannot be resolved in the graph index."""


def _basename(path: str) -> str:
    return PurePosixPath(path).name


def _location_matches(symbol: Symbol, location_file: str, start_line: int, symbol_name: str | None) -> bool:
    if symbol.location.start_line != start_line:
        return False
    symbol_file = symbol.location.file
    if symbol_file == location_file:
        return symbol_name is None or symbol.location.symbol == symbol_name or symbol.name == symbol_name
    if _basename(symbol_file) == _basename(location_file):
        return symbol_name is None or symbol.location.symbol == symbol_name or symbol.name == symbol_name
    return False


def resolve_symbol_ref(index: GraphIndex, ref: SymbolRef) -> str:
    """Resolve a SymbolRef to a stable symbol id in the index."""
    if ref.qualified_name is not None:
        matches = [
            symbol
            for symbol in index.symbols_by_id.values()
            if symbol.qualified_name == ref.qualified_name
        ]
        if len(matches) == 1:
            return matches[0].id
        if len(matches) > 1:
            msg = f"Ambiguous qualified_name: {ref.qualified_name}"
            raise SymbolRefError(msg)

    if ref.package is not None and ref.location is not None and ref.location.symbol is not None:
        qualified = f"{ref.package}.{ref.location.symbol}"
        matches = [
            symbol
            for symbol in index.symbols_by_id.values()
            if symbol.qualified_name == qualified
        ]
        if len(matches) == 1:
            return matches[0].id

    if ref.location is not None:
        location = ref.location
        matches = [
            symbol
            for symbol in index.symbols_by_id.values()
            if _location_matches(symbol, location.file, location.start_line, location.symbol)
        ]
        if len(matches) == 1:
            return matches[0].id
        if len(matches) > 1:
            msg = (
                f"Ambiguous location match for {location.file}:{location.start_line} "
                f"({location.symbol})"
            )
            raise SymbolRefError(msg)

    msg = "Could not resolve SymbolRef to a symbol in the graph index"
    raise SymbolRefError(msg)
