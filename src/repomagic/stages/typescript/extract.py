"""TypeScript/JavaScript Extract stage — symbols, call sites, entry/sink candidates."""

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
from repomagic.stages.typescript.ast_store import DEFAULT_AST_STORE, AstStore
from repomagic.stages.typescript.labels import FileExtractContext, apply_entry_sink_labels
from repomagic.stages.typescript.packages import (
    import_path_for_module,
    module_path_for_file,
    repo_root_from_key,
    resolve_relative_import,
)
from repomagic.stages.typescript.wiring import build_import_bindings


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


def _function_name(func_node: Node) -> str | None:
    name_node = _child_by_field(func_node, "name")
    if name_node is not None:
        return _node_text(name_node)
    line = _line_number(func_node)
    return f"handler_L{line}"


def _member_chain(node: Node) -> tuple[list[str], str | None]:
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
        receiver = ".".join(parts[:-1]) if len(parts) > 1 else None
        return parts, receiver
    receiver = _node_text(current)
    if len(parts) > 1:
        receiver = f"{receiver}.{'.'.join(parts[:-1])}"
    return parts, receiver


def _call_site_fields(func_node: Node) -> tuple[str, list[str] | None, str | None]:
    if func_node.type == "identifier":
        return _node_text(func_node), None, None
    if func_node.type == "member_expression":
        parts, receiver = _member_chain(func_node)
        if not parts:
            return _node_text(func_node), None, None
        return parts[-1], parts, receiver
    return _node_text(func_node), None, None


def _count_arguments(call_node: Node) -> int | None:
    args = _child_by_field(call_node, "arguments")
    if args is None:
        return None
    return len([child for child in args.named_children if child.type not in {"comment"}])


def _import_clause_node(import_node: Node) -> Node | None:
    clause = _child_by_field(import_node, "import_clause")
    if clause is not None:
        return clause
    for child in import_node.named_children:
        if child.type == "import_clause":
            return child
    return None


def _import_source_spec(import_node: Node) -> str | None:
    source_node = _child_by_field(import_node, "source")
    if source_node is not None:
        return _node_text(source_node).strip("'\"")
    for child in import_node.named_children:
        if child.type == "string":
            text = _node_text(child).strip("'\"")
            return text
    return None


def _walk_imports(root: Node, file_path: str) -> list[Import]:
    imports: list[Import] = []
    for child in root.named_children:
        if child.type != "import_statement":
            continue
        source_spec = _import_source_spec(child)
        if source_spec is None:
            continue

        import_clause = _import_clause_node(child)
        if import_clause is None:
            continue

        if import_clause.type == "identifier":
            alias = _node_text(import_clause)
            imported_path = resolve_relative_import(file_path, source_spec)
            line = _line_number(child)
            imports.append(
                Import(
                    id=f"imp:{file_path}:{line}:{imported_path}",
                    file=file_path,
                    imported_path=import_path_for_module(imported_path),
                    alias=alias,
                    is_dot=False,
                    is_blank=False,
                    location=_location(file_path, child),
                )
            )
            continue

        for named in import_clause.named_children:
            if named.type == "identifier":
                default_import = _node_text(named)
                imported_path = resolve_relative_import(file_path, source_spec)
                line = _line_number(child)
                imports.append(
                    Import(
                        id=f"imp:{file_path}:{line}:{imported_path}",
                        file=file_path,
                        imported_path=import_path_for_module(imported_path),
                        alias=default_import,
                        is_dot=False,
                        is_blank=False,
                        location=_location(file_path, child),
                    )
                )
            elif named.type == "named_imports":
                for spec in named.named_children:
                    if spec.type != "import_specifier":
                        continue
                    name_node = _child_by_field(spec, "name")
                    alias_node = _child_by_field(spec, "alias")
                    if name_node is None:
                        continue
                    imported_name = _node_text(name_node)
                    alias = _node_text(alias_node) if alias_node is not None else imported_name
                    imported_path = resolve_relative_import(file_path, source_spec)
                    full_path = f"{import_path_for_module(imported_path)}.{imported_name}"
                    line = _line_number(spec)
                    imports.append(
                        Import(
                            id=f"imp:{file_path}:{line}:{full_path}",
                            file=file_path,
                            imported_path=full_path,
                            alias=alias,
                            is_dot=False,
                            is_blank=False,
                            location=_location(file_path, spec),
                        )
                    )
            elif named.type == "namespace_import":
                name_node = _child_by_field(named, "name")
                if name_node is None:
                    continue
                alias = _node_text(name_node)
                imported_path = resolve_relative_import(file_path, source_spec)
                line = _line_number(child)
                imports.append(
                    Import(
                        id=f"imp:{file_path}:{line}:{imported_path}",
                        file=file_path,
                        imported_path=import_path_for_module(imported_path),
                        alias=alias,
                        is_dot=False,
                        is_blank=False,
                        location=_location(file_path, child),
                    )
                )
    return imports


def _walk_require_imports(root: Node, file_path: str) -> list[Import]:
    imports: list[Import] = []
    for child in root.named_children:
        if child.type != "lexical_declaration" and child.type != "variable_declaration":
            continue
        for decl in child.named_children:
            if decl.type != "variable_declarator":
                continue
            name_node = _child_by_field(decl, "name")
            value = _child_by_field(decl, "value")
            if name_node is None or value is None:
                continue
            if value.type != "call_expression":
                continue
            func = _child_by_field(value, "function")
            if func is None or func.type != "identifier" or _node_text(func) != "require":
                continue
            args = _child_by_field(value, "arguments")
            if args is None or not args.named_children:
                continue
            spec_node = args.named_children[0]
            if spec_node.type != "string":
                continue
            source_spec = _node_text(spec_node).strip("'\"")
            alias = _node_text(name_node)
            imported_path = resolve_relative_import(file_path, source_spec)
            line = _line_number(decl)
            imports.append(
                Import(
                    id=f"imp:{file_path}:{line}:{imported_path}",
                    file=file_path,
                    imported_path=import_path_for_module(imported_path),
                    alias=alias,
                    is_dot=False,
                    is_blank=False,
                    location=_location(file_path, decl),
                )
            )
    return imports


def _emit_symbol(
    *,
    module_name: str,
    package_id: str,
    file_path: str,
    func_node: Node,
    func_name: str,
    symbols: list[Symbol],
    file_symbols: list[Symbol],
    symbol_by_name: dict[str, Symbol],
    function_nodes: dict[str, Node],
) -> str:
    symbol_id = f"sym:{module_name}.{func_name}"
    symbol = Symbol(
        id=symbol_id,
        kind=SymbolKind.FUNC,
        name=func_name,
        qualified_name=f"{module_name}.{func_name}",
        package_id=package_id,
        location=_location(file_path, func_node, symbol=func_name),
    )
    symbols.append(symbol)
    file_symbols.append(symbol)
    symbol_by_name[func_name] = symbol
    function_nodes[symbol_id] = func_node
    return symbol_id


def _extract_calls_from_body(
    body: Node,
    *,
    symbol_id: str,
    file_path: str,
    call_sites: list[CallSite],
) -> None:
    for call_node in _walk_calls(body):
        func = _child_by_field(call_node, "function")
        if func is None:
            continue
        callee_name, selector_parts, receiver_expr = _call_site_fields(func)
        if not callee_name:
            continue
        line = _line_number(call_node)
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
                argument_count=_count_arguments(call_node),
                unresolved_placeholder=True,
            )
        )


class TypeScriptExtractor:
    """Walk TS/JS ParseUnits and emit ExtractBundle IR."""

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
            module_name = module_path_for_file(self._repo_root, file_path)
            package_id = f"pkg:{module_name}"

            packages.append(
                PackageRef(
                    id=package_id,
                    name=module_name.rsplit(".", 1)[-1],
                    module_path=module_name,
                    file=file_path,
                )
            )

            file_imports = _walk_imports(root, file_path) + _walk_require_imports(root, file_path)
            imports.extend(file_imports)

            symbol_by_name: dict[str, Symbol] = {}
            function_nodes: dict[str, Node] = {}
            file_symbols: list[Symbol] = []

            for func_node in _walk_functions(root):
                func_name = _function_name(func_node)
                if func_name is None:
                    continue
                symbol_id = _emit_symbol(
                    module_name=module_name,
                    package_id=package_id,
                    file_path=file_path,
                    func_node=func_node,
                    func_name=func_name,
                    symbols=symbols,
                    file_symbols=file_symbols,
                    symbol_by_name=symbol_by_name,
                    function_nodes=function_nodes,
                )
                body = _child_by_field(func_node, "body")
                if body is not None:
                    _extract_calls_from_body(
                        body,
                        symbol_id=symbol_id,
                        file_path=file_path,
                        call_sites=call_sites,
                    )

            for export_node in _walk_export_functions(root):
                func_node, func_name = export_node
                if func_name in symbol_by_name:
                    continue
                symbol_id = _emit_symbol(
                    module_name=module_name,
                    package_id=package_id,
                    file_path=file_path,
                    func_node=func_node,
                    func_name=func_name,
                    symbols=symbols,
                    file_symbols=file_symbols,
                    symbol_by_name=symbol_by_name,
                    function_nodes=function_nodes,
                )
                body = _child_by_field(func_node, "body")
                if body is not None:
                    _extract_calls_from_body(
                        body,
                        symbol_id=symbol_id,
                        file_path=file_path,
                        call_sites=call_sites,
                    )

            file_call_sites = [cs for cs in call_sites if cs.file == file_path]
            file_contexts.append(
                FileExtractContext(
                    file_path=file_path,
                    module_name=module_name,
                    root=root,
                    imports=file_imports,
                    symbols=file_symbols,
                    call_sites=file_call_sites,
                    symbol_by_name=symbol_by_name,
                    function_nodes=function_nodes,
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
        field_bindings = build_import_bindings(self._repo_key, parse_units, preliminary)
        return preliminary.model_copy(update={"field_bindings": field_bindings})


def _walk_functions(node: Node) -> list[Node]:
    found: list[Node] = []
    seen: set[int] = set()
    stack = [node]
    while stack:
        current = stack.pop()
        if current.type in {"function_declaration", "method_definition", "function_expression"}:
            if id(current) not in seen:
                seen.add(id(current))
                found.append(current)
        if current.type == "arrow_function" and id(current) not in seen:
            seen.add(id(current))
            found.append(current)
        stack.extend(reversed(current.named_children))
    return found


def _walk_export_functions(node: Node) -> list[tuple[Node, str]]:
    found: list[tuple[Node, str]] = []
    for child in node.named_children:
        if child.type != "export_statement":
            continue
        for named in child.named_children:
            if named.type == "function_declaration":
                name_node = _child_by_field(named, "name")
                if name_node is not None:
                    found.append((named, _node_text(name_node)))
            elif named.type == "lexical_declaration":
                for decl in named.named_children:
                    if decl.type != "variable_declarator":
                        continue
                    name_node = _child_by_field(decl, "name")
                    value = _child_by_field(decl, "value")
                    if name_node is None or value is None:
                        continue
                    if value.type not in {"arrow_function", "function_expression"}:
                        continue
                    found.append((value, _node_text(name_node)))
            elif named.type == "variable_declaration":
                for decl in named.named_children:
                    if decl.type != "variable_declarator":
                        continue
                    name_node = _child_by_field(decl, "name")
                    value = _child_by_field(decl, "value")
                    if name_node is None or value is None:
                        continue
                    if value.type not in {"arrow_function", "function_expression"}:
                        continue
                    found.append((value, _node_text(name_node)))
    return found


def _walk_calls(node: Node) -> list[Node]:
    found: list[Node] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if current.type == "call_expression":
            found.append(current)
        stack.extend(reversed(current.named_children))
    return found
