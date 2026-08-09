"""Java Extract stage — symbols, call sites, entry/sink candidates from AST."""

from __future__ import annotations

from tree_sitter import Node

from repomagic.stages.ir import (
    CallSite,
    ExtractBundle,
    Import,
    Location,
    PackageRef,
    ParseUnit,
    Symbol,
    SymbolKind,
)
from repomagic.stages.java.ast_store import DEFAULT_AST_STORE, AstStore
from repomagic.stages.java.labels import FileExtractContext, apply_entry_sink_labels
from repomagic.stages.java.packages import (
    import_alias,
    import_path_from_node,
    package_name_from_root,
    qualified_class_name,
    qualified_method_name,
    repo_root_from_key,
)
from repomagic.stages.java.wiring import build_field_bindings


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


def _node_text(node: Node) -> str:
    return node.text.decode()


def _type_text(type_node: Node) -> str:
    return _node_text(type_node)


def _extract_class_fields(
    package_name: str,
    type_name: str,
    type_symbol_id: str,
    type_body: Node,
    *,
    file_path: str,
    package_id: str,
) -> list[Symbol]:
    symbols: list[Symbol] = []
    for field_decl in _walk_field_declarations(type_body):
        type_node = _child_by_field(field_decl, "type")
        if type_node is None:
            continue
        type_text = _type_text(type_node)
        for declarator in field_decl.named_children:
            if declarator.type != "variable_declarator":
                continue
            name_node = _child_by_field(declarator, "name")
            if name_node is None:
                continue
            field_name = _node_text(name_node)
            qualified = qualified_class_name(package_name, type_name, field_name)
            symbols.append(
                Symbol(
                    id=f"sym:{qualified}",
                    kind=SymbolKind.VAR,
                    name=field_name,
                    qualified_name=type_text,
                    package_id=package_id,
                    location=_location(file_path, declarator, symbol=field_name),
                    parent_symbol_id=type_symbol_id,
                )
            )
    return symbols


def _class_name(class_node: Node) -> str | None:
    name_node = _child_by_field(class_node, "name")
    if name_node is None:
        for child in class_node.named_children:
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


def _find_enclosing_method(node: Node) -> Node | None:
    current = node.parent
    while current is not None:
        if current.type == "method_declaration":
            return current
        current = current.parent
    return None


def _count_arguments(invocation_node: Node) -> int | None:
    args = _child_by_field(invocation_node, "arguments")
    if args is None:
        for child in invocation_node.named_children:
            if child.type == "argument_list":
                args = child
                break
    if args is None:
        return None
    return len([child for child in args.named_children if child.type not in {"comment"}])


def _invocation_fields(invocation_node: Node) -> tuple[str, list[str] | None, str | None]:
    """Map method_invocation to callee name, selector parts, receiver expr."""
    name_node = _child_by_field(invocation_node, "name")
    object_node = _child_by_field(invocation_node, "object")

    if name_node is not None and object_node is not None:
        method_name = _node_text(name_node)
        receiver = _receiver_expr(object_node)
        parts = (receiver.split(".") if receiver else []) + [method_name]
        return method_name, parts, receiver

    identifiers = [child for child in invocation_node.named_children if child.type == "identifier"]
    if len(identifiers) >= 2:
        receiver = _node_text(identifiers[0])
        method_name = _node_text(identifiers[-1])
        return method_name, [receiver, method_name], receiver
    if len(identifiers) == 1:
        method_name = _node_text(identifiers[0])
        return method_name, None, None
    if name_node is not None:
        method_name = _node_text(name_node)
        return method_name, None, None
    return _node_text(invocation_node), None, None


def _receiver_expr(object_node: Node) -> str:
    if object_node.type == "identifier":
        return _node_text(object_node)
    if object_node.type == "field_access":
        return _field_access_chain(object_node)
    if object_node.type == "method_invocation":
        _, parts, receiver = _invocation_fields(object_node)
        if parts:
            return ".".join(parts[:-1]) if len(parts) > 1 else (receiver or "")
        return receiver or _node_text(object_node)
    return _node_text(object_node)


def _field_access_chain(node: Node) -> str:
    object_node = _child_by_field(node, "object")
    field_node = _child_by_field(node, "field")
    field_name = _node_text(field_node) if field_node is not None else ""
    if object_node is None:
        return field_name
    if object_node.type == "identifier":
        return f"{_node_text(object_node)}.{field_name}"
    return f"{_field_access_chain(object_node)}.{field_name}"


def _walk_imports(root: Node, file_path: str) -> list[Import]:
    imports: list[Import] = []
    for child in root.named_children:
        if child.type != "import_declaration":
            continue
        import_path: str | None = None
        is_static = False
        for named in child.named_children:
            if named.type == "static":
                is_static = True
                continue
            path = import_path_from_node(named)
            if path is not None and not path.endswith(".*"):
                import_path = path
        if import_path is None:
            continue
        alias = import_alias(import_path)
        line = _line_number(child)
        imports.append(
            Import(
                id=f"imp:{file_path}:{line}:{import_path}",
                file=file_path,
                imported_path=import_path,
                alias=alias,
                is_dot=False,
                is_blank=False,
                location=_location(file_path, child),
            )
        )
        if is_static:
            imports[-1] = imports[-1].model_copy(update={"alias": import_path.rsplit(".", 1)[-1]})
    return imports


class JavaExtractor:
    """Walk Java ParseUnits and emit ExtractBundle IR."""

    def __init__(
        self,
        repo_key: str,
        ast_store: AstStore | None = None,
    ) -> None:
        self._repo_key = repo_key
        self._ast_store = ast_store if ast_store is not None else DEFAULT_AST_STORE
        self._repo_root = repo_root_from_key(repo_key)

    def extract(self, parse_units: list[ParseUnit]) -> ExtractBundle:
        packages: list[PackageRef] = []
        symbols: list[Symbol] = []
        imports: list[Import] = []
        call_sites: list[CallSite] = []
        file_contexts: list[FileExtractContext] = []

        for parse_unit in parse_units:
            stored = self._ast_store.get(parse_unit.parse_unit_id)
            root = stored.tree.root_node
            file_path = parse_unit.file
            package_name = package_name_from_root(root)
            package_id = f"pkg:{package_name or file_path}"

            packages.append(
                PackageRef(
                    id=package_id,
                    name=package_name.rsplit(".", 1)[-1] if package_name else _file_stem(file_path),
                    module_path=package_name or None,
                    file=file_path,
                )
            )

            file_imports = _walk_imports(root, file_path)
            imports.extend(file_imports)

            symbol_by_name: dict[str, Symbol] = {}
            method_nodes: dict[str, Node] = {}
            file_symbols: list[Symbol] = []

            for type_node in _walk_type_declarations(root):
                type_name = _class_name(type_node)
                if type_name is None:
                    continue
                body = _type_body(type_node)
                if body is None:
                    continue

                type_qualified = qualified_class_name(package_name, type_name)
                type_symbol_id = f"sym:{type_qualified}"
                type_kind = (
                    SymbolKind.TYPE
                    if type_node.type == "interface_declaration"
                    else SymbolKind.TYPE
                )
                type_symbol = Symbol(
                    id=type_symbol_id,
                    kind=type_kind,
                    name=type_name,
                    qualified_name=type_qualified,
                    package_id=package_id,
                    location=_location(file_path, type_node, symbol=type_name),
                )
                symbols.append(type_symbol)
                file_symbols.append(type_symbol)

                if type_node.type == "class_declaration":
                    field_symbols = _extract_class_fields(
                        package_name,
                        type_name,
                        type_symbol_id,
                        body,
                        file_path=file_path,
                        package_id=package_id,
                    )
                    symbols.extend(field_symbols)
                    file_symbols.extend(field_symbols)

                for method_node in _walk_methods(body):
                    method_name = _method_name(method_node)
                    if method_name is None:
                        continue
                    qualified = qualified_method_name(package_name, type_name, method_name)
                    symbol_id = f"sym:{qualified}"
                    symbol = Symbol(
                        id=symbol_id,
                        kind=SymbolKind.METHOD,
                        name=method_name,
                        qualified_name=qualified,
                        package_id=package_id,
                        location=_location(file_path, method_node, symbol=method_name),
                        receiver=type_name,
                    )
                    symbols.append(symbol)
                    file_symbols.append(symbol)
                    symbol_by_name[method_name] = symbol
                    method_nodes[symbol_id] = method_node

                    method_body = _child_by_field(method_node, "body")
                    if method_body is None:
                        continue
                    for invocation in _walk_method_invocations(method_body):
                        callee_name, selector_parts, receiver_expr = _invocation_fields(invocation)
                        if not callee_name:
                            continue
                        line = _line_number(invocation)
                        call_site_id = f"cs:{file_path}:{line}:{callee_name}"
                        call_sites.append(
                            CallSite(
                                id=call_site_id,
                                file=file_path,
                                location=Location(file=file_path, start_line=line, end_line=line),
                                enclosing_symbol_id=symbol_id,
                                callee_name=callee_name,
                                selector_parts=selector_parts,
                                receiver_expr=receiver_expr,
                                argument_count=_count_arguments(invocation),
                                unresolved_placeholder=True,
                            )
                        )

            file_call_sites = [cs for cs in call_sites if cs.file == file_path]
            file_contexts.append(
                FileExtractContext(
                    file_path=file_path,
                    package_name=package_name,
                    root=root,
                    imports=file_imports,
                    symbols=file_symbols,
                    call_sites=file_call_sites,
                    symbol_by_name=symbol_by_name,
                    method_nodes=method_nodes,
                    file_text=stored.source.decode(),
                )
            )

        entry_candidates, sink_candidates = apply_entry_sink_labels(file_contexts, symbols)
        preliminary = ExtractBundle(
            repo_key=self._repo_key,
            packages=packages,
            symbols=symbols,
            imports=imports,
            call_sites=call_sites,
            entry_candidates=entry_candidates,
            sink_candidates=sink_candidates,
        )
        field_bindings = build_field_bindings(
            self._repo_key,
            parse_units,
            preliminary,
            ast_store=self._ast_store,
        )
        return preliminary.model_copy(update={"field_bindings": field_bindings})


def _file_stem(file_path: str) -> str:
    stem = file_path.rsplit("/", 1)[-1]
    if stem.endswith(".java"):
        return stem[:-5]
    return stem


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


def _walk_field_declarations(type_body: Node) -> list[Node]:
    found: list[Node] = []
    for child in type_body.named_children:
        if child.type == "field_declaration":
            found.append(child)
    return found


def _walk_methods(type_body: Node) -> list[Node]:
    found: list[Node] = []
    for child in type_body.named_children:
        if child.type == "method_declaration":
            found.append(child)
    return found


def _walk_method_invocations(node: Node) -> list[Node]:
    found: list[Node] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if current.type == "method_invocation":
            found.append(current)
        stack.extend(reversed(current.named_children))
    return found
