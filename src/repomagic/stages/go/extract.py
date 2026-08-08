"""Go Extract stage — symbols, call sites, entry/sink candidates from AST."""

from __future__ import annotations

from tree_sitter import Node

from repomagic.stages.go.ast_store import DEFAULT_AST_STORE, AstStore
from repomagic.stages.go.labels import FileExtractContext, apply_entry_sink_labels
from repomagic.stages.go.wiring import build_field_bindings
from repomagic.stages.go.packages import file_import_path, read_module_path, repo_root_from_key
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


def _find_enclosing_symbol(node: Node) -> Node | None:
    current = node.parent
    while current is not None:
        if current.type in {"function_declaration", "method_declaration"}:
            return current
        current = current.parent
    return None


def _function_name(func_node: Node) -> str | None:
    name_node = _child_by_field(func_node, "name")
    if name_node is None:
        return None
    return name_node.text.decode()


def _method_receiver_name(method_node: Node) -> str | None:
    receiver = _child_by_field(method_node, "receiver")
    if receiver is None:
        return None
    for child in receiver.named_children:
        if child.type == "parameter_declaration":
            type_node = _child_by_field(child, "type")
            if type_node is None:
                continue
            return _receiver_type_name(type_node)
    return None


def _receiver_type_name(type_node: Node) -> str:
    if type_node.type == "pointer_type":
        inner = _child_by_field(type_node, "type") or type_node.named_children[0]
        return _receiver_type_name(inner)
    if type_node.type == "type_identifier":
        return type_node.text.decode()
    return type_node.text.decode()


def _count_arguments(call_node: Node) -> int | None:
    args_node = _child_by_field(call_node, "arguments")
    if args_node is None:
        return None
    count = 0
    for child in args_node.named_children:
        if child.type not in {"comment"}:
            count += 1
    return count


def _selector_chain(func_node: Node) -> tuple[list[str], str | None]:
    """Return selector parts and receiver expression for a call target."""
    if func_node.type == "identifier":
        return [], None

    parts: list[str] = []
    current = func_node
    while current.type == "selector_expression":
        field = _child_by_field(current, "field")
        if field is None:
            break
        parts.insert(0, field.text.decode())
        operand = _child_by_field(current, "operand")
        if operand is None:
            break
        current = operand

    if not parts:
        return [], None

    if current.type == "identifier":
        parts.insert(0, current.text.decode())
        receiver_expr = ".".join(parts[:-1]) if len(parts) > 1 else None
        return parts, receiver_expr or None

    receiver_expr = _node_text(current)
    if len(parts) > 1:
        receiver_expr = f"{receiver_expr}.{'.'.join(parts[:-1])}"
    return parts, receiver_expr


def _call_site_fields(call_node: Node) -> tuple[str, list[str] | None, str | None]:
    func_node = _child_by_field(call_node, "function")
    if func_node is None:
        return "", None, None

    if func_node.type == "identifier":
        return func_node.text.decode(), None, None

    parts, receiver_expr = _selector_chain(func_node)
    if not parts:
        return _node_text(func_node), None, None
    return parts[-1], parts, receiver_expr


def _walk_imports(root: Node, file_path: str) -> list[Import]:
    imports: list[Import] = []
    for child in root.named_children:
        if child.type != "import_declaration":
            continue
        import_spec_list = None
        for named in child.named_children:
            if named.type == "import_spec_list":
                import_spec_list = named
                break
        if import_spec_list is None:
            continue
        for spec in import_spec_list.named_children:
            if spec.type != "import_spec":
                continue
            path_node = _child_by_field(spec, "path")
            if path_node is None:
                continue
            imported_path = path_node.text.decode().strip('"')
            alias: str | None = None
            is_dot = False
            is_blank = False
            name_node = _child_by_field(spec, "name")
            if name_node is not None:
                name_text = name_node.text.decode()
                if name_text == ".":
                    is_dot = True
                elif name_text == "_":
                    is_blank = True
                else:
                    alias = name_text
            if alias is None and not is_dot and not is_blank:
                alias = imported_path.rsplit("/", 1)[-1]
            line = _line_number(spec)
            imports.append(
                Import(
                    id=f"imp:{file_path}:{line}:{imported_path}",
                    file=file_path,
                    imported_path=imported_path,
                    alias=alias,
                    is_dot=is_dot,
                    is_blank=is_blank,
                    location=_location(file_path, spec),
                )
            )
    return imports


def _is_interface_type(type_node: Node) -> bool:
    if type_node.type == "interface_type":
        return True
    if type_node.type == "type_identifier":
        return False
    for child in type_node.named_children:
        if child.type == "interface_type":
            return True
    return False


def _extract_struct_fields(
    type_name: str,
    type_symbol_id: str,
    struct_node: Node,
    *,
    file_path: str,
    package_id: str,
    interface_types: set[str],
) -> list[Symbol]:
    symbols: list[Symbol] = []
    for child in struct_node.named_children:
        if child.type != "field_declaration_list":
            continue
        for field_decl in child.named_children:
            if field_decl.type != "field_declaration":
                continue
            name_node = _child_by_field(field_decl, "name")
            type_node = _child_by_field(field_decl, "type")
            if name_node is None or type_node is None:
                continue
            field_name = name_node.text.decode()
            type_text = _node_text(type_node)
            if _is_interface_type(type_node):
                interface_types.add(type_name)
            symbols.append(
                Symbol(
                    id=f"sym:{type_name}.{field_name}",
                    kind=SymbolKind.VAR,
                    name=field_name,
                    qualified_name=type_text,
                    package_id=package_id,
                    location=_location(file_path, field_decl, symbol=field_name),
                    parent_symbol_id=type_symbol_id,
                )
            )
    return symbols


class GoExtractor:
    """Walk Go ParseUnits and emit ExtractBundle IR."""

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

            package_name = _find_package_name(root)
            if package_name is None:
                continue

            module_path = read_module_path(self._repo_key, file_path)
            import_path = (
                file_import_path(module_path, self._repo_root, file_path)
                if module_path
                else package_name
            )
            package_id = f"pkg:{import_path}"

            packages.append(
                PackageRef(
                    id=package_id,
                    name=package_name,
                    module_path=module_path,
                    file=file_path,
                )
            )

            file_imports = _walk_imports(root, file_path)
            imports.extend(file_imports)

            interface_types: set[str] = set()
            symbol_by_name: dict[str, Symbol] = {}
            method_nodes: dict[str, Node] = {}
            file_symbols: list[Symbol] = []

            for child in root.named_children:
                if child.type == "type_declaration":
                    for spec in child.named_children:
                        if spec.type != "type_spec":
                            continue
                        type_name_node = _child_by_field(spec, "name")
                        type_node = _child_by_field(spec, "type")
                        if type_name_node is None or type_node is None:
                            continue
                        type_name = type_name_node.text.decode()
                        if _is_interface_type(type_node):
                            interface_types.add(type_name)
                        type_symbol_id = f"sym:{package_name}.{type_name}"
                        type_symbol = Symbol(
                            id=type_symbol_id,
                            kind=SymbolKind.TYPE,
                            name=type_name,
                            qualified_name=f"{package_name}.{type_name}",
                            package_id=package_id,
                            location=_location(file_path, spec, symbol=type_name),
                        )
                        symbols.append(type_symbol)
                        if type_node.type == "struct_type":
                            symbols.extend(
                                _extract_struct_fields(
                                    type_name,
                                    type_symbol_id,
                                    type_node,
                                    file_path=file_path,
                                    package_id=package_id,
                                    interface_types=interface_types,
                                )
                            )

                if child.type not in {"function_declaration", "method_declaration"}:
                    continue

                if child.type == "function_declaration":
                    func_name = _function_name(child)
                    if func_name is None:
                        continue
                    receiver_name = None
                    symbol_label = func_name
                else:
                    func_name = _function_name(child)
                    receiver_name = _method_receiver_name(child)
                    if func_name is None or receiver_name is None:
                        continue
                    symbol_label = f"{receiver_name}.{func_name}"

                symbol_id = f"sym:{package_name}.{symbol_label}"
                symbol = Symbol(
                    id=symbol_id,
                    kind=SymbolKind.METHOD if child.type == "method_declaration" else SymbolKind.FUNC,
                    name=func_name,
                    qualified_name=f"{package_name}.{symbol_label}",
                    package_id=package_id,
                    location=_location(file_path, child, symbol=symbol_label),
                    receiver=receiver_name,
                )
                symbols.append(symbol)
                file_symbols.append(symbol)
                symbol_by_name[func_name] = symbol
                method_nodes[symbol_id] = child

                body = _child_by_field(child, "body")
                if body is None:
                    continue

                for call_node in _walk_call_expressions(body):
                    callee_name, selector_parts, receiver_expr = _call_site_fields(call_node)
                    if not callee_name:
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
                            selector_parts=selector_parts,
                            receiver_expr=receiver_expr,
                            argument_count=_count_arguments(call_node),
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
