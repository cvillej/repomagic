"""Go Extract stage — symbols, call sites, entry/sink candidates from AST."""

from __future__ import annotations

import re
from pathlib import Path

from tree_sitter import Node

from repomagic.stages.go.ast_store import DEFAULT_AST_STORE, AstStore
from repomagic.stages.ir import (
    CallSite,
    Confidence,
    EntryCandidate,
    EntryKind,
    ExtractBundle,
    Location,
    PackageRef,
    ParseUnit,
    SinkCandidate,
    SinkKind,
    Symbol,
    SymbolKind,
)

_MODULE_PATH_RE = re.compile(r"^module\s+(\S+)", re.MULTILINE)


def _line_number(node: Node) -> int:
    return node.start_point[0] + 1


def _end_line(node: Node) -> int:
    return node.end_point[0] + 1


def _location(file_path: str, node: Node, *, symbol: str | None = None) -> Location:
    return Location(
        file=file_path,
        start_line=_line_number(node),
        end_line=_end_line(node),
        symbol=symbol,
    )


def _child_by_field(node: Node, field_name: str) -> Node | None:
    return node.child_by_field_name(field_name)


def _find_package_name(root: Node) -> str | None:
    for child in root.named_children:
        if child.type != "package_clause":
            continue
        package_id = _child_by_field(child, "name")
        if package_id is None:
            for named in child.named_children:
                if named.type == "package_identifier":
                    package_id = named
                    break
        if package_id is not None:
            return package_id.text.decode()
    return None


def _find_enclosing_function(node: Node) -> Node | None:
    current = node.parent
    while current is not None:
        if current.type == "function_declaration":
            return current
        current = current.parent
    return None


def _function_name(func_node: Node) -> str | None:
    name_node = _child_by_field(func_node, "name")
    if name_node is None:
        return None
    return name_node.text.decode()


def _count_arguments(call_node: Node) -> int | None:
    args_node = _child_by_field(call_node, "arguments")
    if args_node is None:
        return None
    count = 0
    for child in args_node.named_children:
        if child.type not in {"comment"}:
            count += 1
    return count


def _bare_callee_name(call_node: Node) -> str | None:
    func_node = _child_by_field(call_node, "function")
    if func_node is None:
        return None
    if func_node.type != "identifier":
        return None
    return func_node.text.decode()


def _read_module_path(repo_key: str, file_path: str) -> str | None:
    repo_root = Path(repo_key)
    file_dir = repo_root if repo_root.is_dir() else Path(file_path).parent
    go_mod = file_dir / "go.mod"
    if not go_mod.is_file():
        return None
    match = _MODULE_PATH_RE.search(go_mod.read_text(encoding="utf-8"))
    return match.group(1) if match else None


class GoExtractor:
    """Walk Go ParseUnits and emit ExtractBundle IR."""

    def __init__(
        self,
        repo_key: str,
        ast_store: AstStore | None = None,
    ) -> None:
        self._repo_key = repo_key
        self._ast_store = ast_store if ast_store is not None else DEFAULT_AST_STORE

    def extract(self, parse_units: list[ParseUnit]) -> ExtractBundle:
        packages: list[PackageRef] = []
        symbols: list[Symbol] = []
        call_sites: list[CallSite] = []
        entry_candidates: list[EntryCandidate] = []
        sink_candidates: list[SinkCandidate] = []

        for parse_unit in parse_units:
            stored = self._ast_store.get(parse_unit.parse_unit_id)
            root = stored.tree.root_node
            file_path = parse_unit.file

            package_name = _find_package_name(root)
            if package_name is None:
                continue

            package_id = f"pkg:{package_name}"
            module_path = _read_module_path(self._repo_key, file_path)
            packages.append(
                PackageRef(
                    id=package_id,
                    name=package_name,
                    module_path=module_path,
                    file=file_path,
                )
            )

            symbol_by_name: dict[str, Symbol] = {}

            for child in root.named_children:
                if child.type != "function_declaration":
                    continue

                func_name = _function_name(child)
                if func_name is None:
                    continue

                symbol_id = f"sym:{package_name}.{func_name}"
                symbol = Symbol(
                    id=symbol_id,
                    kind=SymbolKind.FUNC,
                    name=func_name,
                    qualified_name=f"{package_name}.{func_name}",
                    package_id=package_id,
                    location=_location(file_path, child, symbol=func_name),
                )
                symbols.append(symbol)
                symbol_by_name[func_name] = symbol

                body = _child_by_field(child, "body")
                if body is None:
                    continue

                for call_node in _walk_call_expressions(body):
                    callee_name = _bare_callee_name(call_node)
                    if callee_name is None:
                        continue

                    line = _line_number(call_node)
                    call_site_id = f"cs:{file_path}:{line}"
                    call_sites.append(
                        CallSite(
                            id=call_site_id,
                            file=file_path,
                            location=Location(
                                file=file_path,
                                start_line=line,
                                end_line=line,
                            ),
                            enclosing_symbol_id=symbol_id,
                            callee_name=callee_name,
                            argument_count=_count_arguments(call_node),
                            unresolved_placeholder=True,
                        )
                    )

            for name, symbol in symbol_by_name.items():
                if name == "Entry":
                    entry_candidates.append(
                        EntryCandidate(
                            symbol_id=symbol.id,
                            kind=EntryKind.FUNCTION,
                            location=symbol.location,
                            heuristic="function_entry_by_name",
                            discovery_confidence=Confidence.HYPOTHESIS,
                        )
                    )
                if name == "SinkDB":
                    sink_candidates.append(
                        SinkCandidate(
                            symbol_id=symbol.id,
                            kind=SinkKind.DB,
                            location=symbol.location,
                            heuristic="db_sink_by_name",
                            discovery_confidence=Confidence.HYPOTHESIS,
                        )
                    )

        return ExtractBundle(
            repo_key=self._repo_key,
            packages=packages,
            symbols=symbols,
            imports=[],
            call_sites=call_sites,
            entry_candidates=entry_candidates,
            sink_candidates=sink_candidates,
        )


def _walk_call_expressions(node: Node) -> list[Node]:
    """Depth-first collect call_expression nodes under node."""
    found: list[Node] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if current.type == "call_expression":
            found.append(current)
        stack.extend(reversed(current.named_children))
    return found
