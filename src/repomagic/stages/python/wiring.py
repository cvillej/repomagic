"""FastAPI Depends / Annotated dependency wiring."""

from __future__ import annotations

import re

from tree_sitter import Node

from repomagic.stages.ir import DependencyBinding, ExtractBundle, ParseUnit, Symbol, SymbolKind
from repomagic.stages.python.ast_store import DEFAULT_AST_STORE, AstStore
from repomagic.stages.python.packages import repo_root_from_key

_DEPENDS_RE = re.compile(r"Depends\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)")
_ANNOTATED_ALIAS_RE = re.compile(
    r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*Annotated\[",
    re.MULTILINE,
)


def build_dependency_bindings(
    repo_key: str,
    parse_units: list[ParseUnit],
    bundle: ExtractBundle,
    *,
    ast_store: AstStore | None = None,
) -> list[DependencyBinding]:
    """Map handler parameters using Depends/Annotated aliases to dependency functions."""
    store = ast_store if ast_store is not None else DEFAULT_AST_STORE
    symbol_by_id = {symbol.id: symbol for symbol in bundle.symbols}
    symbols_by_module: dict[str, list[Symbol]] = {}
    for symbol in bundle.symbols:
        package_key = symbol.package_id.removeprefix("pkg:")
        symbols_by_module.setdefault(package_key, []).append(symbol)

    type_aliases: dict[str, dict[str, str]] = {}
    imports_by_file: dict[str, dict[str, str]] = {}
    for parse_unit in parse_units:
        stored = store.get(parse_unit.parse_unit_id)
        module_key = _module_key_for_file(repo_key, parse_unit.file)
        aliases = _parse_type_aliases(stored.source.decode())
        if aliases:
            type_aliases[module_key] = aliases
        imports_by_file[parse_unit.file] = _parse_import_aliases(bundle.imports, parse_unit.file)

    bindings: list[DependencyBinding] = []
    for parse_unit in parse_units:
        stored = store.get(parse_unit.parse_unit_id)
        module_key = _module_key_for_file(repo_key, parse_unit.file)
        file_imports = imports_by_file.get(parse_unit.file, {})
        for func_node in _walk_functions(stored.tree.root_node):
            func_name = _function_name(func_node)
            if func_name is None:
                continue
            symbol_id = f"sym:{module_key}.{func_name}"
            handler = symbol_by_id.get(symbol_id)
            if handler is None:
                continue
            params = _child_by_field(func_node, "parameters")
            if params is None:
                continue
            for param in params.named_children:
                if param.type != "typed_parameter":
                    continue
                param_name_node = _parameter_name_node(param)
                type_node = _parameter_type_node(param)
                if param_name_node is None or type_node is None:
                    continue
                param_name = _node_text(param_name_node)
                type_text = _node_text(type_node)
                dep_target = _dependency_name_from_type(
                    type_text,
                    type_aliases.get(module_key, {}),
                    file_imports,
                    type_aliases,
                    module_key,
                )
                if dep_target is None:
                    continue
                dep_name, dep_module = dep_target
                dep_symbol = None
                if dep_module is not None:
                    for symbol in symbols_by_module.get(dep_module, []):
                        if symbol.name == dep_name and symbol.kind == SymbolKind.FUNC:
                            dep_symbol = symbol
                            break
                if dep_symbol is None:
                    dep_symbol = _find_function_symbol(symbols_by_module, module_key, dep_name)
                if dep_symbol is None:
                    dep_symbol = _find_function_symbol_global(bundle.symbols, dep_name)
                if dep_symbol is None:
                    continue
                bindings.append(
                    DependencyBinding(
                        handler_symbol_id=handler.id,
                        param_name=param_name,
                        dependency_symbol_id=dep_symbol.id,
                        note=f"Parameter {param_name} uses Depends({dep_name})",
                    )
                )
    return bindings


def _parse_import_aliases(imports: list, file_path: str) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for imp in imports:
        if imp.file != file_path or not imp.alias:
            continue
        aliases[imp.alias] = imp.imported_path
    return aliases


def _module_key_for_file(repo_key: str, file_path: str) -> str:
    from repomagic.stages.python.packages import module_path_for_file

    return module_path_for_file(repo_root_from_key(repo_key), file_path)


def _parse_type_aliases(source: str) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for match in _ANNOTATED_ALIAS_RE.finditer(source):
        alias_name = match.group(1)
        snippet = source[match.start() : match.start() + 200]
        dep_match = _DEPENDS_RE.search(snippet)
        if dep_match:
            aliases[alias_name] = dep_match.group(1)
    return aliases


def _dependency_name_from_type(
    type_text: str,
    module_aliases: dict[str, str],
    file_imports: dict[str, str],
    all_type_aliases: dict[str, dict[str, str]],
    current_module: str,
) -> tuple[str, str | None] | None:
    text = type_text.strip()
    if text in module_aliases:
        return module_aliases[text], current_module
    if "." in text:
        prefix, alias_name = text.rsplit(".", 1)
        imported_module = file_imports.get(prefix)
        if imported_module is not None:
            remote_aliases = all_type_aliases.get(imported_module, {})
            if alias_name in remote_aliases:
                return remote_aliases[alias_name], imported_module
    dep_match = _DEPENDS_RE.search(text)
    if dep_match:
        return dep_match.group(1), current_module
    return None


def _find_function_symbol(
    symbols_by_module: dict[str, list[Symbol]],
    current_module: str,
    name: str,
) -> Symbol | None:
    for symbol in symbols_by_module.get(current_module, []):
        if symbol.name == name and symbol.kind == SymbolKind.FUNC:
            return symbol
    parent = current_module.rsplit(".", 1)[0] if "." in current_module else "app"
    for symbol in symbols_by_module.get(parent, []):
        if symbol.name == name and symbol.kind == SymbolKind.FUNC:
            return symbol
    return None


def _find_function_symbol_global(symbols: list[Symbol], name: str) -> Symbol | None:
    matches = [symbol for symbol in symbols if symbol.name == name and symbol.kind == SymbolKind.FUNC]
    if len(matches) == 1:
        return matches[0]
    return None


def _parameter_name_node(param_node: Node) -> Node | None:
    name_node = _child_by_field(param_node, "name")
    if name_node is not None:
        return name_node
    for child in param_node.named_children:
        if child.type == "identifier":
            return child
    return None


def _parameter_type_node(param_node: Node) -> Node | None:
    type_node = _child_by_field(param_node, "type")
    if type_node is not None:
        return type_node
    for child in param_node.named_children:
        if child.type == "type":
            return child
    return None


def _child_by_field(node: Node, field_name: str) -> Node | None:
    return node.child_by_field_name(field_name)


def _node_text(node: Node) -> str:
    return node.text.decode()


def _function_name(func_node: Node) -> str | None:
    name_node = _child_by_field(func_node, "name")
    if name_node is None:
        return None
    return _node_text(name_node)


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
