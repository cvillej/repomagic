"""Spring entry and DB sink labeling heuristics for Java Extract."""

from __future__ import annotations

from dataclasses import dataclass, field

from tree_sitter import Node

from repomagic.stages.ir import (
    CallSite,
    Confidence,
    EntryCandidate,
    EntryKind,
    Import,
    Location,
    SinkCandidate,
    SinkKind,
    Symbol,
)

SPRING_CONTROLLER_ANNOTATIONS = frozenset({"RestController", "Controller"})
SPRING_MAPPING_ANNOTATIONS = frozenset(
    {
        "GetMapping",
        "PostMapping",
        "PutMapping",
        "DeleteMapping",
        "PatchMapping",
        "RequestMapping",
    }
)
SPRING_DATA_REPOSITORY_BASES = frozenset({"Repository", "CrudRepository", "JpaRepository"})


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


def _child_by_field(node: Node, field_name: str) -> Node | None:
    return node.child_by_field_name(field_name)


def _node_text(node: Node) -> str:
    return node.text.decode()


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


def _modifiers_node(type_or_method: Node) -> Node | None:
    for child in type_or_method.named_children:
        if child.type == "modifiers":
            return child
    return None


def _annotation_name(annotation_node: Node) -> str | None:
    if annotation_node.type == "marker_annotation":
        for child in annotation_node.named_children:
            if child.type == "identifier":
                return _node_text(child)
        return None
    if annotation_node.type == "annotation":
        name_node = _child_by_field(annotation_node, "name")
        if name_node is None:
            for child in annotation_node.named_children:
                if child.type == "identifier":
                    return _node_text(child)
            return None
        return _node_text(name_node)
    return None


def _annotation_names(modifiers: Node | None) -> set[str]:
    if modifiers is None:
        return set()
    names: set[str] = set()
    for child in modifiers.named_children:
        if child.type not in {"marker_annotation", "annotation"}:
            continue
        name = _annotation_name(child)
        if name is not None:
            names.add(name)
    return names


def _first_string_arg(annotation_node: Node) -> str | None:
    if annotation_node.type != "annotation":
        return None
    for child in annotation_node.named_children:
        if child.type != "annotation_argument_list":
            continue
        for arg in child.named_children:
            if arg.type == "string_literal":
                text = _node_text(arg).strip('"')
                return text
    return None


def _mapping_route_hint(modifiers: Node | None) -> str | None:
    if modifiers is None:
        return None
    for child in modifiers.named_children:
        if child.type != "annotation":
            continue
        name = _annotation_name(child)
        if name is None or name not in SPRING_MAPPING_ANNOTATIONS:
            continue
        route = _first_string_arg(child)
        if route is not None:
            return route
    return None


def _type_name(type_node: Node) -> str | None:
    name_node = _child_by_field(type_node, "name")
    if name_node is None:
        for child in type_node.named_children:
            if child.type == "identifier":
                return _node_text(child)
        return None
    return _node_text(name_node)


def _method_name(method_node: Node) -> str | None:
    name_node = _child_by_field(method_node, "name")
    if name_node is None:
        for child in method_node.named_children:
            if child.type == "identifier":
                return _node_text(child)
        return None
    return _node_text(name_node)


def _is_spring_controller(type_node: Node) -> bool:
    modifiers = _modifiers_node(type_node)
    return bool(_annotation_names(modifiers) & SPRING_CONTROLLER_ANNOTATIONS)


def _extends_spring_data_repository(type_node: Node) -> bool:
    for child in type_node.named_children:
        if child.type != "extends_interfaces":
            continue
        for type_node_child in child.named_children:
            if type_node_child.type == "type_list":
                for listed in type_node_child.named_children:
                    base = _spring_data_base_name(listed)
                    if base is not None:
                        return True
            else:
                base = _spring_data_base_name(type_node_child)
                if base is not None:
                    return True
    return False


def _spring_data_base_name(type_node: Node) -> str | None:
    if type_node.type == "type_identifier":
        name = _node_text(type_node)
        return name if name in SPRING_DATA_REPOSITORY_BASES else None
    if type_node.type == "generic_type":
        base = _child_by_field(type_node, "type")
        if base is None:
            for child in type_node.named_children:
                if child.type == "type_identifier":
                    name = _node_text(child)
                    return name if name in SPRING_DATA_REPOSITORY_BASES else None
            return None
        if base.type == "type_identifier":
            name = _node_text(base)
            return name if name in SPRING_DATA_REPOSITORY_BASES else None
    if type_node.type == "scoped_type_identifier":
        for child in reversed(type_node.named_children):
            if child.type == "identifier":
                name = _node_text(child)
                return name if name in SPRING_DATA_REPOSITORY_BASES else None
    return None


def _repository_operation_hint(method_name: str) -> str | None:
    if method_name in {"save", "saveAll"}:
        return "SAVE"
    if method_name.startswith("delete"):
        return "DELETE"
    if method_name.startswith("find"):
        return "FIND"
    if method_name.startswith("exists"):
        return "EXISTS"
    if method_name.startswith("count"):
        return "COUNT"
    return None


def _is_repository_sink_method(method_name: str) -> bool:
    return _repository_operation_hint(method_name) is not None


def _walk_type_declarations(node: Node) -> list[Node]:
    found: list[Node] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if current.type in {"class_declaration", "interface_declaration"}:
            found.append(current)
        stack.extend(reversed(current.named_children))
    return found


def _type_body(type_node: Node) -> Node | None:
    body = _child_by_field(type_node, "body")
    if body is not None:
        return body
    for child in type_node.named_children:
        if child.type in {"class_body", "interface_body"}:
            return child
    return None


def _symbol_for_method(
    context: FileExtractContext,
    package_name: str,
    type_name: str,
    method_name: str,
) -> Symbol | None:
    if package_name:
        qualified = f"{package_name}.{type_name}.{method_name}"
    else:
        qualified = f"{type_name}.{method_name}"
    symbol_id = f"sym:{qualified}"
    for symbol in context.symbols:
        if symbol.id == symbol_id:
            return symbol
    return context.symbol_by_name.get(method_name)


def _find_entry_candidates(
    context: FileExtractContext,
    all_symbols: list[Symbol],
) -> list[EntryCandidate]:
    entries: list[EntryCandidate] = []
    symbol_by_id = {symbol.id: symbol for symbol in all_symbols}

    for type_node in _walk_type_declarations(context.root):
        if type_node.type != "class_declaration":
            continue
        if not _is_spring_controller(type_node):
            continue
        type_name = _type_name(type_node)
        if type_name is None:
            continue
        body = _type_body(type_node)
        if body is None:
            continue

        for method_node in body.named_children:
            if method_node.type != "method_declaration":
                continue
            method_name = _method_name(method_node)
            if method_name is None:
                continue
            modifiers = _modifiers_node(method_node)
            mapping_names = _annotation_names(modifiers)
            if not mapping_names & SPRING_MAPPING_ANNOTATIONS:
                continue
            symbol = _symbol_for_method(context, context.package_name, type_name, method_name)
            if symbol is None:
                continue
            entries.append(
                EntryCandidate(
                    symbol_id=symbol.id,
                    kind=EntryKind.HTTP_HANDLER,
                    location=symbol_by_id[symbol.id].location,
                    heuristic="spring_request_mapping",
                    discovery_confidence=Confidence.CONFIDENT,
                    route_hint=_mapping_route_hint(modifiers),
                )
            )
    return entries


def _find_sink_candidates(context: FileExtractContext) -> list[SinkCandidate]:
    sinks: list[SinkCandidate] = []

    for type_node in _walk_type_declarations(context.root):
        if type_node.type != "interface_declaration":
            continue
        if not _extends_spring_data_repository(type_node):
            continue
        type_name = _type_name(type_node)
        if type_name is None:
            continue
        body = _type_body(type_node)
        if body is None:
            continue

        for method_node in body.named_children:
            if method_node.type != "method_declaration":
                continue
            method_name = _method_name(method_node)
            if method_name is None or not _is_repository_sink_method(method_name):
                continue
            symbol = _symbol_for_method(context, context.package_name, type_name, method_name)
            if symbol is None:
                continue
            sinks.append(
                SinkCandidate(
                    symbol_id=symbol.id,
                    kind=SinkKind.DB,
                    location=symbol.location,
                    heuristic="spring_data_repository_method",
                    discovery_confidence=Confidence.CONFIDENT,
                    operation_hint=_repository_operation_hint(method_name),
                )
            )
    return sinks


def apply_entry_sink_labels(
    contexts: list[FileExtractContext],
    symbols: list[Symbol],
) -> tuple[list[EntryCandidate], list[SinkCandidate]]:
    entries: list[EntryCandidate] = []
    sinks: list[SinkCandidate] = []
    for context in contexts:
        entries.extend(_find_entry_candidates(context, symbols))
        sinks.extend(_find_sink_candidates(context))
    return entries, sinks
