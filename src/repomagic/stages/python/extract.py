"""Python Extract stage — symbols, call sites, entry/sink candidates from AST."""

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
from repomagic.stages.python.ast_store import DEFAULT_AST_STORE, AstStore
from repomagic.stages.python.labels import FileExtractContext, apply_entry_sink_labels
from repomagic.stages.python.packages import (
    import_path_for_module,
    module_path_for_file,
    repo_root_from_key,
)
from repomagic.stages.python.wiring import build_dependency_bindings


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


def _find_enclosing_function(node: Node) -> Node | None:
    current = node.parent
    while current is not None:
        if current.type == "function_definition":
            return current
        if current.type == "decorated_definition":
            for child in current.named_children:
                if child.type == "function_definition":
                    return child
        current = current.parent
    return None


def _function_name(func_node: Node) -> str | None:
    name_node = _child_by_field(func_node, "name")
    if name_node is None:
        return None
    return _node_text(name_node)


def _count_arguments(call_node: Node) -> int | None:
    args = _child_by_field(call_node, "arguments")
    if args is None:
        return None
    return len([child for child in args.named_children if child.type not in {"comment"}])


def _attribute_chain(node: Node) -> tuple[list[str], str | None]:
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
        receiver_expr = ".".join(parts[:-1]) if len(parts) > 1 else None
        return parts, receiver_expr
    receiver_expr = _node_text(current)
    if len(parts) > 1:
        receiver_expr = f"{receiver_expr}.{'.'.join(parts[:-1])}"
    return parts, receiver_expr


def _call_site_fields(func_node: Node) -> tuple[str, list[str] | None, str | None]:
    if func_node.type == "identifier":
        return _node_text(func_node), None, None
    if func_node.type == "attribute":
        parts, receiver_expr = _attribute_chain(func_node)
        if not parts:
            return _node_text(func_node), None, None
        return parts[-1], parts, receiver_expr
    return _node_text(func_node), None, None


def _walk_imports(root: Node, file_path: str, module_name: str) -> list[Import]:
    imports: list[Import] = []
    for child in root.named_children:
        if child.type == "import_statement":
            for name_node in child.named_children:
                if name_node.type != "dotted_name" and name_node.type != "aliased_import":
                    continue
                imported_path, alias = _parse_import_name(name_node, module_name)
                if imported_path is None:
                    continue
                line = _line_number(name_node)
                imports.append(
                    Import(
                        id=f"imp:{file_path}:{line}:{imported_path}",
                        file=file_path,
                        imported_path=imported_path,
                        alias=alias,
                        is_dot=False,
                        is_blank=False,
                        location=_location(file_path, name_node),
                    )
                )
        if child.type != "import_from_statement":
            continue
        module_node = _child_by_field(child, "module_name")
        base_module = _node_text(module_node) if module_node is not None else ""
        module_start = module_node.start_byte if module_node is not None else -1
        for name_node in child.named_children:
            if name_node.start_byte == module_start:
                continue
            if name_node.type == "wildcard_import":
                continue
            if name_node.type not in {"dotted_name", "aliased_import", "identifier"}:
                continue
            imported_path, alias = _parse_from_import(base_module, name_node)
            if imported_path is None:
                continue
            line = _line_number(name_node)
            imports.append(
                Import(
                    id=f"imp:{file_path}:{line}:{imported_path}",
                    file=file_path,
                    imported_path=imported_path,
                    alias=alias,
                    is_dot=False,
                    is_blank=False,
                    location=_location(file_path, name_node),
                )
            )
    return imports


def _parse_import_name(node: Node, _module_name: str) -> tuple[str | None, str | None]:
    if node.type == "aliased_import":
        name_node = _child_by_field(node, "name")
        alias_node = _child_by_field(node, "alias")
        if name_node is None:
            return None, None
        imported_path = _node_text(name_node).replace(".", ".")
        alias = _node_text(alias_node) if alias_node is not None else imported_path.split(".")[-1]
        return import_path_for_module(imported_path), alias
    if node.type == "dotted_name":
        imported_path = _node_text(node)
        alias = imported_path.split(".")[-1]
        return import_path_for_module(imported_path), alias
    return None, None


def _parse_from_import(base_module: str, node: Node) -> tuple[str | None, str | None]:
    if node.type == "aliased_import":
        name_node = _child_by_field(node, "name")
        alias_node = _child_by_field(node, "alias")
        if name_node is None:
            return None, None
        name = _node_text(name_node)
        alias = _node_text(alias_node) if alias_node is not None else name
        imported_path = f"{base_module}.{name}" if base_module else name
        return import_path_for_module(imported_path), alias
    if node.type in {"dotted_name", "identifier"}:
        name = _node_text(node)
        alias = name.split(".")[-1]
        imported_path = f"{base_module}.{name}" if base_module else name
        return import_path_for_module(imported_path), alias
    return None, None


class PythonExtractor:
    """Walk Python ParseUnits and emit ExtractBundle IR."""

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

            file_imports = _walk_imports(root, file_path, module_name)
            imports.extend(file_imports)

            symbol_by_name: dict[str, Symbol] = {}
            function_nodes: dict[str, Node] = {}
            file_symbols: list[Symbol] = []

            for func_node in _walk_functions(root):
                func_name = _function_name(func_node)
                if func_name is None:
                    continue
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

                body = _child_by_field(func_node, "body")
                if body is None:
                    continue
                for call_node in _walk_calls(body):
                    callee_name, selector_parts, receiver_expr = _call_site_fields(
                        _child_by_field(call_node, "function") or call_node
                    )
                    if not callee_name:
                        continue
                    line = _line_number(call_node)
                    call_site_id = f"cs:{file_path}:{line}"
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
        dependency_bindings = build_dependency_bindings(
            self._repo_key,
            parse_units,
            preliminary,
            ast_store=self._ast_store,
        )
        return preliminary.model_copy(update={"dependency_bindings": dependency_bindings})


def _walk_functions(node: Node) -> list[Node]:
    found: list[Node] = []
    seen: set[int] = set()
    stack = [node]
    while stack:
        current = stack.pop()
        if current.type == "decorated_definition":
            for child in current.named_children:
                if child.type == "function_definition" and id(child) not in seen:
                    seen.add(id(child))
                    found.append(child)
            for child in reversed(current.named_children):
                if child.type != "function_definition":
                    stack.append(child)
            continue
        if current.type == "function_definition" and id(current) not in seen:
            parent = current.parent
            if parent is not None and parent.type == "decorated_definition":
                continue
            seen.add(id(current))
            found.append(current)
        stack.extend(reversed(current.named_children))
    return found


def _walk_calls(node: Node) -> list[Node]:
    found: list[Node] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if current.type == "call":
            found.append(current)
        stack.extend(reversed(current.named_children))
    return found
