"""Express entry and DB sink labeling heuristics for TypeScript/JavaScript Extract."""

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

EXPRESS_ROUTE_METHODS = frozenset({"get", "post", "put", "delete", "patch", "use", "all"})
EXPRESS_RECEIVER_NAMES = frozenset({"router", "app", "api"})
PRISMA_DB_METHODS = frozenset(
    {
        "create",
        "createMany",
        "update",
        "updateMany",
        "upsert",
        "delete",
        "deleteMany",
        "findUnique",
        "findFirst",
        "findMany",
        "count",
    }
)
MONGOOSE_DB_METHODS = frozenset({"save", "remove", "deleteOne", "find", "findOne", "findById", "create"})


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


def _member_chain(node: Node) -> list[str]:
    parts: list[str] = []
    current = node
    while current.type == "member_expression":
        prop = _child_by_field(current, "property")
        if prop is None:
            break
        parts.insert(0, _node_text(prop))
        current = _child_by_field(current, "object") or current
    if current.type == "identifier":
        parts.insert(0, _node_text(current))
    return parts


def _call_route_method(call_node: Node) -> tuple[str | None, str | None]:
    func = _child_by_field(call_node, "function")
    if func is None or func.type != "member_expression":
        return None, None
    parts = _member_chain(func)
    if len(parts) < 2:
        return None, None
    receiver, method = parts[0], parts[-1]
    if method.lower() not in EXPRESS_ROUTE_METHODS:
        return None, None
    if receiver not in EXPRESS_RECEIVER_NAMES:
        return None, None
    return receiver, method.lower()


def _first_string_arg(call_node: Node) -> str | None:
    args = _child_by_field(call_node, "arguments")
    if args is None:
        return None
    for child in args.named_children:
        if child.type == "string":
            text = _node_text(child).strip("'\"`")
            return text
        if child.type == "template_string":
            return _node_text(child)
    return None


def _handler_argument(call_node: Node) -> Node | None:
    args = _child_by_field(call_node, "arguments")
    if args is None:
        return None
    candidates = [
        child
        for child in args.named_children
        if child.type
        in {
            "arrow_function",
            "function_expression",
            "function_declaration",
            "identifier",
        }
    ]
    if not candidates:
        return None
    return candidates[-1]


def _symbol_for_node(context: FileExtractContext, handler_node: Node) -> Symbol | None:
    if handler_node.type == "identifier":
        return context.symbol_by_name.get(_node_text(handler_node))
    name_node = _child_by_field(handler_node, "name")
    if name_node is not None:
        return context.symbol_by_name.get(_node_text(name_node))
    line = _line_number(handler_node)
    synthetic = f"handler_L{line}"
    return context.symbol_by_name.get(synthetic)


def _find_entry_candidates(
    context: FileExtractContext,
    all_symbols: list[Symbol],
) -> list[EntryCandidate]:
    entries: list[EntryCandidate] = []
    symbol_by_id = {symbol.id: symbol for symbol in all_symbols}

    stack = [context.root]
    while stack:
        node = stack.pop()
        if node.type == "call_expression":
            _, method = _call_route_method(node)
            if method is not None:
                handler = _handler_argument(node)
                if handler is not None:
                    symbol = _symbol_for_node(context, handler)
                    if symbol is not None:
                        entries.append(
                            EntryCandidate(
                                symbol_id=symbol.id,
                                kind=EntryKind.HTTP_HANDLER,
                                location=symbol_by_id[symbol.id].location,
                                heuristic="express_router_method",
                                discovery_confidence=Confidence.CONFIDENT,
                                route_hint=_first_string_arg(node),
                            )
                        )
        stack.extend(reversed(node.named_children))
    return entries


def _prisma_operation_hint(parts: list[str]) -> str | None:
    if len(parts) < 3:
        return None
    if parts[0] != "prisma":
        return None
    method = parts[-1]
    if method not in PRISMA_DB_METHODS:
        return None
    return method.upper()


def _mongoose_operation_hint(parts: list[str]) -> str | None:
    if len(parts) < 2:
        return None
    method = parts[-1]
    if method not in MONGOOSE_DB_METHODS:
        return None
    return method.upper()


def _call_site_fields(func_node: Node) -> tuple[str, list[str] | None, str | None]:
    if func_node.type == "identifier":
        return _node_text(func_node), None, None
    if func_node.type == "member_expression":
        parts = _member_chain(func_node)
        if not parts:
            return _node_text(func_node), None, None
        receiver = ".".join(parts[:-1]) if len(parts) > 1 else None
        return parts[-1], parts, receiver
    return _node_text(func_node), None, None


def _call_node_for_site(context: FileExtractContext, call_site: CallSite) -> Node | None:
    line = call_site.location.start_line
    stack = [context.root]
    while stack:
        current = stack.pop()
        if current.type == "call_expression" and _line_number(current) == line:
            func = _child_by_field(current, "function")
            if func is not None:
                callee_name, _, _ = _call_site_fields(func)
                if callee_name == call_site.callee_name:
                    return current
        stack.extend(reversed(current.named_children))
    return None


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
        if func is None:
            continue

        parts: list[str] = []
        if func.type == "member_expression":
            parts = _member_chain(func)
        elif func.type == "identifier":
            parts = [_node_text(func)]

        if not parts:
            continue

        enclosing = symbol_by_id.get(call_site.enclosing_symbol_id)
        if enclosing is None:
            continue

        heuristic: str | None = None
        operation_hint: str | None = None

        prisma_hint = _prisma_operation_hint(parts)
        if prisma_hint is not None:
            heuristic = "prisma_client_method"
            operation_hint = prisma_hint
        else:
            mongoose_hint = _mongoose_operation_hint(parts)
            if mongoose_hint is not None:
                heuristic = "mongoose_model_method"
                operation_hint = mongoose_hint

        if heuristic is None:
            continue

        sinks.append(
            SinkCandidate(
                symbol_id=call_site.enclosing_symbol_id,
                kind=SinkKind.DB,
                location=call_site.location,
                heuristic=heuristic,
                discovery_confidence=Confidence.CONFIDENT,
                operation_hint=operation_hint,
                call_site_id=call_site.id,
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
        sinks.extend(_find_sink_candidates(context, symbols))
    return entries, sinks
