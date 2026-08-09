"""FastAPI entry and DB sink labeling heuristics for Python Extract."""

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

FASTAPI_ROUTE_METHODS = frozenset(
    {"get", "post", "put", "delete", "patch", "head", "options", "trace", "api_route"}
)

SESSION_WRITE_METHODS = frozenset({"add", "commit", "refresh", "delete", "merge"})
SESSION_EXEC_METHODS = frozenset({"exec", "execute", "scalar", "scalars"})


@dataclass
class FileExtractContext:
    file_path: str
    module_name: str
    root: Node
    imports: list[Import]
    symbols: list[Symbol]
    call_sites: list[CallSite]
    symbol_by_name: dict[str, Symbol] = field(default_factory=dict)
    function_nodes: dict[str, Node] = field(default_factory=dict)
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


def _decorator_call_name(decorator_node: Node) -> tuple[str | None, str | None]:
    """Return (receiver_name, method_name) for @router.post(...) style decorators."""
    call = decorator_node
    if call.type == "decorator":
        for child in call.named_children:
            if child.type == "call":
                call = child
                break
            if child.type in {"attribute", "identifier", "call"}:
                call = child
                break

    if call.type != "call":
        if call.type == "attribute":
            attr = _child_by_field(call, "attribute")
            obj = _child_by_field(call, "object")
            if attr is not None and obj is not None:
                return _node_text(obj), _node_text(attr)
        return None, None

    func = _child_by_field(call, "function")
    if func is None:
        return None, None
    if func.type == "attribute":
        attr = _child_by_field(func, "attribute")
        obj = _child_by_field(func, "object")
        if attr is not None and obj is not None:
            return _node_text(obj), _node_text(attr)
    if func.type == "identifier":
        return None, _node_text(func)
    return None, None


def _is_fastapi_route_decorator(decorator_node: Node) -> bool:
    _, method = _decorator_call_name(decorator_node)
    return method is not None and method.lower() in FASTAPI_ROUTE_METHODS


def _function_definition_node(node: Node) -> Node | None:
    if node.type == "function_definition":
        return node
    if node.type == "decorated_definition":
        for child in node.named_children:
            if child.type == "function_definition":
                return child
    return None


def _function_name(func_node: Node) -> str | None:
    name_node = _child_by_field(func_node, "name")
    if name_node is None:
        return None
    return _node_text(name_node)


def _find_entry_candidates(
    context: FileExtractContext,
    all_symbols: list[Symbol],
) -> list[EntryCandidate]:
    entries: list[EntryCandidate] = []
    symbol_by_id = {symbol.id: symbol for symbol in all_symbols}

    for child in context.root.named_children:
        if child.type != "decorated_definition":
            continue
        if not any(_is_fastapi_route_decorator(dec) for dec in _decorator_nodes(child)):
            continue
        func_node = _function_definition_node(child)
        if func_node is None:
            continue
        func_name = _function_name(func_node)
        if func_name is None:
            continue
        symbol = context.symbol_by_name.get(func_name)
        if symbol is None:
            continue

        route_hint = None
        for dec in _decorator_nodes(child):
            if not _is_fastapi_route_decorator(dec):
                continue
            call = _decorator_call(dec)
            if call is not None:
                route_hint = _first_string_arg(call)

        entries.append(
            EntryCandidate(
                symbol_id=symbol.id,
                kind=EntryKind.HTTP_HANDLER,
                location=symbol_by_id[symbol.id].location,
                heuristic="fastapi_api_route_decorator",
                discovery_confidence=Confidence.CONFIDENT,
                route_hint=route_hint,
            )
        )
    return entries


def _decorator_nodes(decorated: Node) -> list[Node]:
    decorators: list[Node] = []
    for child in decorated.named_children:
        if child.type == "decorator":
            decorators.append(child)
    return decorators


def _decorator_call(decorator_node: Node) -> Node | None:
    for child in decorator_node.named_children:
        if child.type == "call":
            return child
        if child.type == "attribute":
            return None
    return None


def _first_string_arg(call_node: Node) -> str | None:
    args = _child_by_field(call_node, "arguments")
    if args is None:
        return None
    for child in args.named_children:
        if child.type == "string":
            text = _node_text(child).strip("'\"")
            return text
    return None


def _attribute_chain(node: Node) -> list[str]:
    parts: list[str] = []
    current = node
    while current.type == "attribute":
        attr = _child_by_field(current, "attribute")
        if attr is None:
            break
        parts.insert(0, _node_text(attr))
        current = _child_by_field(current, "object") or current
    if current.type == "identifier":
        parts.insert(0, _node_text(current))
    return parts


SETTINGS_OBJECT_NAMES = frozenset({"settings"})


def _find_config_sink_candidates(
    context: FileExtractContext,
    all_symbols: list[Symbol],
) -> list[SinkCandidate]:
    sinks: list[SinkCandidate] = []
    symbol_by_id = {symbol.id: symbol for symbol in all_symbols}

    for call_site in context.call_sites:
        call_node = _call_node_for_site(context, call_site)
        if call_node is None:
            continue

        enclosing = symbol_by_id.get(call_site.enclosing_symbol_id)
        if enclosing is None:
            continue

        for node in _walk_attribute_nodes(call_node):
            parts = _attribute_chain(node)
            if len(parts) < 2:
                continue
            if parts[0] not in SETTINGS_OBJECT_NAMES:
                continue
            field_name = parts[-1]
            sinks.append(
                SinkCandidate(
                    symbol_id=call_site.enclosing_symbol_id,
                    kind=SinkKind.CONFIG,
                    location=call_site.location,
                    heuristic="settings_field_read",
                    discovery_confidence=Confidence.CONFIDENT,
                    operation_hint=field_name,
                    call_site_id=call_site.id,
                )
            )
    return sinks


def _walk_attribute_nodes(node: Node) -> list[Node]:
    found: list[Node] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if current.type == "attribute":
            found.append(current)
        stack.extend(reversed(current.named_children))
    return found


def _find_sink_candidates(
    context: FileExtractContext,
    all_symbols: list[Symbol],
) -> list[SinkCandidate]:
    sinks: list[SinkCandidate] = []
    symbol_by_id = {symbol.id: symbol for symbol in all_symbols}

    for call_site in context.call_sites:
        call_node = _call_node_for_site(context, call_site)
        if call_node is None:
            continue
        func = _child_by_field(call_node, "function")
        if func is None or func.type != "attribute":
            continue
        parts = _attribute_chain(func)
        if len(parts) < 2:
            continue
        method = parts[-1]
        receiver = parts[-2]

        enclosing = symbol_by_id.get(call_site.enclosing_symbol_id)
        if enclosing is None:
            continue

        heuristic: str | None = None
        operation_hint: str | None = None
        confidence = Confidence.CONFIDENT

        if method in SESSION_WRITE_METHODS:
            heuristic = "sqlmodel_session_write"
            operation_hint = method.upper()
        elif method in SESSION_EXEC_METHODS:
            heuristic = "sqlmodel_session_exec"
            operation_hint = "EXEC"

        if heuristic is None:
            continue

        if receiver not in {"session", "db"} and not receiver.endswith("session"):
            confidence = Confidence.HYPOTHESIS

        sinks.append(
            SinkCandidate(
                symbol_id=call_site.enclosing_symbol_id,
                kind=SinkKind.DB,
                location=call_site.location,
                heuristic=heuristic,
                discovery_confidence=confidence,
                operation_hint=operation_hint,
                call_site_id=call_site.id,
            )
        )

    for symbol in context.symbols:
        if symbol.name == "create_item" and "crud" in symbol.qualified_name:
            sinks.append(
                SinkCandidate(
                    symbol_id=symbol.id,
                    kind=SinkKind.DB,
                    location=symbol.location,
                    heuristic="repository_method_name",
                    discovery_confidence=Confidence.HYPOTHESIS,
                    operation_hint="CREATE",
                )
            )

    return sinks


def _call_node_for_site(context: FileExtractContext, call_site: CallSite) -> Node | None:
    line = call_site.location.start_line
    stack = [context.root]
    while stack:
        current = stack.pop()
        if current.type == "call" and _line_number(current) == line:
            return current
        stack.extend(reversed(current.named_children))
    return None


def apply_entry_sink_labels(
    contexts: list[FileExtractContext],
    symbols: list[Symbol],
) -> tuple[list[EntryCandidate], list[SinkCandidate]]:
    entries: list[EntryCandidate] = []
    sinks: list[SinkCandidate] = []
    for context in contexts:
        entries.extend(_find_entry_candidates(context, symbols))
        sinks.extend(_find_sink_candidates(context, symbols))
        sinks.extend(_find_config_sink_candidates(context, symbols))
    return entries, sinks
