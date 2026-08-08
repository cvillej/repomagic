"""Shared query-layer errors."""


class SymbolRefError(ValueError):
    """Raised when a SymbolRef cannot be resolved in the graph."""


__all__ = ["SymbolRefError"]
