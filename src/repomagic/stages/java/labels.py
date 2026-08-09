"""Spring entry/sink labeling — stub until P18 scope 954."""

from __future__ import annotations

from dataclasses import dataclass, field

from tree_sitter import Node

from repomagic.stages.ir import (
    CallSite,
    EntryCandidate,
    Import,
    SinkCandidate,
    Symbol,
)


@dataclass
class FileExtractContext:
    file_path: str
    package_name: str
    root: Node
    imports: list[Import]
    symbols: list[Symbol]
    call_sites: list[CallSite]
    symbol_by_name: dict[str, Symbol] = field(default_factory=dict)
    method_nodes: dict[str, Node] = field(default_factory=dict)
    file_text: str = ""


def apply_entry_sink_labels(
    _contexts: list[FileExtractContext],
    _symbols: list[Symbol],
) -> tuple[list[EntryCandidate], list[SinkCandidate]]:
    """No-op stub; Spring heuristics land in scope 954."""
    return [], []
