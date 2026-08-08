"""Thin constructor wiring — New* field maps and same-function DI bindings."""

from __future__ import annotations

from dataclasses import dataclass

from tree_sitter import Node

from repomagic.stages.go.ast_store import AstStore
from repomagic.stages.go.packages import read_module_path, repo_root_from_key
from repomagic.stages.ir import (
    ConstructorFieldMap,
    ExtractBundle,
    FieldBinding,
    FieldBindingEvidence,
    Import,
    ParseUnit,
)


def _child_by_field(node: Node, field_name: str) -> Node | None:
    return node.child_by_field_name(field_name)


def _node_text(node: Node) -> str:
    return node.text.decode()


def _line_number(node: Node) -> int:
    return node.start_point[0] + 1


@dataclass(frozen=True)
class ConcreteType:
    package_id: str
    type_name: str
    is_pointer: bool


@dataclass(frozen=True)
class NewConstructorInfo:
    symbol_id: str
    package_id: str
    owner_type: str
    return_is_pointer: bool
    field_maps: tuple[ConstructorFieldMap, ...]


def build_field_bindings(
    repo_key: str,
    parse_units: list[ParseUnit],
    bundle: ExtractBundle,
    *,
    ast_store: AstStore,
) -> list[FieldBinding]:
    """Derive interface field bindings from New* constructors and wiring calls."""
    repo_root = repo_root_from_key(repo_key)

    imports_by_file: dict[str, list[Import]] = {}
    for imp in bundle.imports:
        imports_by_file.setdefault(imp.file, []).append(imp)

    alias_by_file: dict[str, dict[str, Import]] = {}
    for file_path, file_imports in imports_by_file.items():
        alias_by_file[file_path] = {
            imp.alias: imp for imp in file_imports if imp.alias and not imp.is_blank
        }

    import_path_to_package: dict[str, str] = {}
    package_id_to_name: dict[str, str] = {}
    file_to_package_name: dict[str, str] = {}
    for package in bundle.packages:
        import_path = package.id.removeprefix("pkg:")
        import_path_to_package[import_path] = package.id
        package_id_to_name[package.id] = package.name
        file_to_package_name[package.file] = package.name

    symbol_ids = {symbol.id for symbol in bundle.symbols}

    constructors: dict[str, NewConstructorInfo] = {}
    for parse_unit in parse_units:
        stored = ast_store.get(parse_unit.parse_unit_id)
        root = stored.tree.root_node
        file_path = parse_unit.file
        package_id = _package_id_for_file(bundle, file_path)
        package_name = file_to_package_name.get(file_path)
        if package_id is None or package_name is None:
            continue

        for child in root.named_children:
            if child.type != "function_declaration":
                continue
            name_node = _child_by_field(child, "name")
            if name_node is None:
                continue
            func_name = name_node.text.decode()
            if not func_name.startswith("New"):
                continue

            symbol_id = f"sym:{package_name}.{func_name}"
            if symbol_id not in symbol_ids:
                continue

            owner_info = _parse_new_return_type(child, package_id)
            if owner_info is None:
                continue
            owner_type, return_is_pointer = owner_info
            param_names = _parameter_names(child)
            field_maps = _extract_constructor_field_maps(
                child,
                constructor_symbol_id=symbol_id,
                owner_package_id=package_id,
                owner_type=owner_type,
                param_names=param_names,
            )
            constructors[symbol_id] = NewConstructorInfo(
                symbol_id=symbol_id,
                package_id=package_id,
                owner_type=owner_type,
                return_is_pointer=return_is_pointer,
                field_maps=tuple(field_maps),
            )

    binding_candidates: dict[tuple[str, str, str], list[FieldBinding]] = {}

    for parse_unit in parse_units:
        stored = ast_store.get(parse_unit.parse_unit_id)
        root = stored.tree.root_node
        file_path = parse_unit.file

        file_aliases = alias_by_file.get(file_path, {})
        module_path = read_module_path(repo_key, file_path)

        for child in root.named_children:
            if child.type not in {"function_declaration", "method_declaration"}:
                continue
            body = _child_by_field(child, "body")
            if body is None:
                continue
            _process_function_body(
                body,
                file_path=file_path,
                file_aliases=file_aliases,
                module_path=module_path,
                repo_root=repo_root,
                import_path_to_package=import_path_to_package,
                package_id_to_name=package_id_to_name,
                file_to_package_name=file_to_package_name,
                constructors=constructors,
                binding_candidates=binding_candidates,
            )

    return _merge_unique_bindings(binding_candidates)


def _package_id_for_file(bundle: ExtractBundle, file_path: str) -> str | None:
    for package in bundle.packages:
        if package.file == file_path:
            return package.id
    return None


def _package_name_for_file(bundle: ExtractBundle, file_path: str) -> str | None:
    for package in bundle.packages:
        if package.file == file_path:
            return package.name
    return None


def _parse_new_return_type(func_node: Node, package_id: str) -> tuple[str, bool] | None:
    result_node = _child_by_field(func_node, "result")
    if result_node is None:
        return None

    type_node = result_node
    if type_node.type == "parameter_list":
        for child in type_node.named_children:
            if child.type == "parameter_declaration":
                inner_type = _child_by_field(child, "type")
                if inner_type is not None:
                    return _parse_type_identifier(inner_type, package_id)
        return None

    return _parse_type_identifier(type_node, package_id)


def _parse_type_identifier(type_node: Node, default_package_id: str) -> tuple[str, bool] | None:
    is_pointer = False
    current = type_node
    if current.type == "pointer_type":
        is_pointer = True
        inner = _child_by_field(current, "type") or (
            current.named_children[0] if current.named_children else None
        )
        if inner is None:
            return None
        current = inner

    if current.type == "type_identifier":
        return current.text.decode(), is_pointer

    if current.type == "qualified_type":
        name_node = _child_by_field(current, "name") or (
            current.named_children[-1] if current.named_children else None
        )
        if name_node is None:
            return None
        return name_node.text.decode(), is_pointer

    return None


def _parameter_names(func_node: Node) -> list[str]:
    names: list[str] = []
    params = _child_by_field(func_node, "parameters") or _child_by_field(func_node, "params")
    if params is None:
        return names
    for param in params.named_children:
        if param.type != "parameter_declaration":
            continue
        name_node = _child_by_field(param, "name")
        if name_node is None:
            continue
        if name_node.type == "identifier":
            names.append(name_node.text.decode())
        else:
            for ident in name_node.named_children:
                if ident.type == "identifier":
                    names.append(ident.text.decode())
    return names


def _extract_constructor_field_maps(
    func_node: Node,
    *,
    constructor_symbol_id: str,
    owner_package_id: str,
    owner_type: str,
    param_names: list[str],
) -> list[ConstructorFieldMap]:
    body = _child_by_field(func_node, "body")
    if body is None:
        return []

    param_index = {name: idx for idx, name in enumerate(param_names)}
    maps: list[ConstructorFieldMap] = []

    for stmt in _walk_statements(body):
        if stmt.type != "return_statement":
            continue
        result = _child_by_field(stmt, "result")
        if result is None:
            for child in stmt.named_children:
                if child.type == "expression_list":
                    result = child
                    break
        if result is None:
            continue
        for literal in _walk_composite_literals(result):
            for field_name, value_expr in _composite_literal_fields(literal):
                value_expr = _unwrap_expression(value_expr)
                if value_expr.type != "identifier":
                    continue
                param_name = value_expr.text.decode()
                if param_name not in param_index:
                    continue
                declared_type = _field_declared_type(func_node, owner_type, field_name)
                maps.append(
                    ConstructorFieldMap(
                        constructor_symbol_id=constructor_symbol_id,
                        owner_package_id=owner_package_id,
                        owner_type=owner_type,
                        field_name=field_name,
                        param_index=param_index[param_name],
                        declared_field_type=declared_type or param_name,
                    )
                )
    return maps


def _field_declared_type(func_node: Node, owner_type: str, field_name: str) -> str | None:
    # Declared type lives on struct field symbols in the same file; wiring uses param flow.
    _ = func_node
    _ = owner_type
    _ = field_name
    return None


def _walk_statements(body: Node) -> list[Node]:
    statements: list[Node] = []
    stack = list(body.named_children)
    while stack:
        current = stack.pop()
        if current.type in {
            "return_statement",
            "short_var_declaration",
            "assignment_statement",
            "expression_statement",
        }:
            statements.append(current)
        stack.extend(reversed(current.named_children))
    return statements


def _walk_composite_literals(node: Node) -> list[Node]:
    found: list[Node] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if current.type == "composite_literal":
            found.append(current)
        stack.extend(reversed(current.named_children))
    return found


def _composite_literal_fields(literal: Node) -> list[tuple[str, Node]]:
    fields: list[tuple[str, Node]] = []
    literal_value = _child_by_field(literal, "body") or _child_by_field(literal, "literal_value")
    if literal_value is None:
        for child in literal.named_children:
            if child.type in {"literal_value", "field_identifier_list"}:
                literal_value = child
                break
    if literal_value is None:
        return fields

    for child in literal_value.named_children:
        if child.type != "keyed_element":
            continue

        key_node = _child_by_field(child, "key")
        value_node = _child_by_field(child, "value")
        if key_node is not None and value_node is not None:
            field_name = _field_name_from_key(key_node)
            if field_name is not None:
                fields.append((field_name, value_node))
            continue

        elements = [element for element in child.named_children if element.type == "literal_element"]
        if len(elements) < 2:
            continue
        field_name = _field_name_from_key(elements[0])
        if field_name is None:
            continue
        value_expr = elements[1]
        if value_expr.named_children:
            value_expr = value_expr.named_children[0]
        fields.append((field_name, value_expr))
    return fields


def _field_name_from_key(key_node: Node) -> str | None:
    if key_node.type in {"field_identifier", "identifier"}:
        return key_node.text.decode()
    if key_node.type == "literal_element" and key_node.named_children:
        inner = key_node.named_children[0]
        if inner.type in {"field_identifier", "identifier"}:
            return inner.text.decode()
    return None


def _unwrap_expression(node: Node) -> Node:
    current = node
    while current.type == "literal_element" and current.named_children:
        current = current.named_children[0]
    return current


def _process_function_body(
    body: Node,
    *,
    file_path: str,
    file_aliases: dict[str, Import],
    module_path: str | None,
    repo_root,
    import_path_to_package: dict[str, str],
    package_id_to_name: dict[str, str],
    file_to_package_name: dict[str, str],
    constructors: dict[str, NewConstructorInfo],
    binding_candidates: dict[tuple[str, str, str], list[FieldBinding]],
) -> None:
    locals: dict[str, ConcreteType] = {}

    for stmt in _walk_statements(body):
        _process_statement(
            stmt,
            file_path=file_path,
            file_aliases=file_aliases,
            module_path=module_path,
            repo_root=repo_root,
            import_path_to_package=import_path_to_package,
            package_id_to_name=package_id_to_name,
            file_to_package_name=file_to_package_name,
            constructors=constructors,
            binding_candidates=binding_candidates,
            locals=locals,
        )


def _process_statement(
    stmt: Node,
    *,
    file_path: str,
    file_aliases: dict[str, Import],
    module_path: str | None,
    repo_root,
    import_path_to_package: dict[str, str],
    package_id_to_name: dict[str, str],
    file_to_package_name: dict[str, str],
    constructors: dict[str, NewConstructorInfo],
    binding_candidates: dict[tuple[str, str, str], list[FieldBinding]],
    locals: dict[str, ConcreteType],
) -> None:
    shared = {
        "file_path": file_path,
        "file_aliases": file_aliases,
        "module_path": module_path,
        "repo_root": repo_root,
        "import_path_to_package": import_path_to_package,
        "package_id_to_name": package_id_to_name,
        "file_to_package_name": file_to_package_name,
        "constructors": constructors,
        "binding_candidates": binding_candidates,
        "locals": locals,
    }

    if stmt.type == "short_var_declaration":
        left = _child_by_field(stmt, "left")
        right = _child_by_field(stmt, "right")
        if left is None or right is None:
            return
        left_names = _expression_identifiers(left)
        right_exprs = list(right.named_children)
        for name, expr in zip(left_names, right_exprs, strict=False):
            concrete = _concrete_type_from_expr(expr, **shared)
            if concrete is not None:
                locals[name] = concrete
            _maybe_record_bindings_from_call(expr, **shared)
        return

    if stmt.type == "assignment_statement":
        left = _child_by_field(stmt, "left")
        right = _child_by_field(stmt, "right")
        if left is None or right is None:
            return
        left_names = _expression_identifiers(left)
        right_exprs = list(right.named_children)
        for name, expr in zip(left_names, right_exprs, strict=False):
            concrete = _concrete_type_from_expr(expr, **shared)
            if concrete is not None:
                locals[name] = concrete
            _maybe_record_bindings_from_call(expr, **shared)
        return

    if stmt.type == "expression_statement":
        expr = stmt.named_children[0] if stmt.named_children else None
        if expr is not None:
            _maybe_record_bindings_from_call(expr, **shared)


def _expression_identifiers(expr_list: Node) -> list[str]:
    names: list[str] = []
    for child in expr_list.named_children:
        if child.type == "identifier":
            names.append(child.text.decode())
        elif child.type == "expression_list":
            names.extend(_expression_identifiers(child))
    return names


def _concrete_type_from_expr(
    expr: Node,
    *,
    file_path: str,
    file_aliases: dict[str, Import],
    module_path: str | None,
    repo_root,
    import_path_to_package: dict[str, str],
    package_id_to_name: dict[str, str],
    file_to_package_name: dict[str, str],
    constructors: dict[str, NewConstructorInfo],
    binding_candidates: dict[tuple[str, str, str], list[FieldBinding]],
    locals: dict[str, ConcreteType],
) -> ConcreteType | None:
    call_info = _parse_new_call(
        expr,
        file_path,
        file_aliases,
        import_path_to_package,
        package_id_to_name,
        file_to_package_name,
    )
    if call_info is None:
        if expr.type == "identifier":
            return locals.get(expr.text.decode())
        return None

    constructor_symbol_id, _args = call_info
    constructor = constructors.get(constructor_symbol_id)
    if constructor is None:
        return None
    return ConcreteType(
        package_id=constructor.package_id,
        type_name=constructor.owner_type,
        is_pointer=constructor.return_is_pointer,
    )


def _maybe_record_bindings_from_call(
    expr: Node,
    *,
    file_path: str,
    file_aliases: dict[str, Import],
    module_path: str | None,
    repo_root,
    import_path_to_package: dict[str, str],
    package_id_to_name: dict[str, str],
    file_to_package_name: dict[str, str],
    constructors: dict[str, NewConstructorInfo],
    binding_candidates: dict[tuple[str, str, str], list[FieldBinding]],
    locals: dict[str, ConcreteType],
) -> None:
    call_info = _parse_new_call(
        expr,
        file_path,
        file_aliases,
        import_path_to_package,
        package_id_to_name,
        file_to_package_name,
    )
    if call_info is None:
        return

    constructor_symbol_id, arg_exprs = call_info
    constructor = constructors.get(constructor_symbol_id)
    if constructor is None:
        return

    call_site_id = f"cs:{file_path}:{_line_number(expr)}"

    for field_map in constructor.field_maps:
        if field_map.param_index >= len(arg_exprs):
            continue
        arg_expr = arg_exprs[field_map.param_index]
        concrete = _concrete_type_from_arg(
            arg_expr,
            file_path=file_path,
            file_aliases=file_aliases,
            module_path=module_path,
            repo_root=repo_root,
            import_path_to_package=import_path_to_package,
            package_id_to_name=package_id_to_name,
            file_to_package_name=file_to_package_name,
            constructors=constructors,
            binding_candidates=binding_candidates,
            locals=locals,
        )
        if concrete is None:
            continue

        import_id = _import_id_for_package(file_path, file_aliases, concrete.package_id)
        key = (
            field_map.owner_package_id,
            field_map.owner_type,
            field_map.field_name,
        )
        binding = FieldBinding(
            owner_package_id=field_map.owner_package_id,
            owner_type=field_map.owner_type,
            field_name=field_map.field_name,
            concrete_package_id=concrete.package_id,
            concrete_type=concrete.type_name,
            is_pointer=concrete.is_pointer,
            evidence=FieldBindingEvidence(
                constructor_symbol_id=constructor_symbol_id,
                wiring_call_site_id=call_site_id,
                import_id=import_id,
                note=(
                    f"Constructor wiring: {field_map.field_name} bound to "
                    f"{concrete.type_name} via {constructor_symbol_id.rsplit('.', 1)[-1]}"
                ),
            ),
        )
        binding_candidates.setdefault(key, []).append(binding)


def _concrete_type_from_arg(
    arg_expr: Node,
    *,
    file_path: str,
    file_aliases: dict[str, Import],
    module_path: str | None,
    repo_root,
    import_path_to_package: dict[str, str],
    package_id_to_name: dict[str, str],
    file_to_package_name: dict[str, str],
    constructors: dict[str, NewConstructorInfo],
    binding_candidates: dict[tuple[str, str, str], list[FieldBinding]],
    locals: dict[str, ConcreteType],
) -> ConcreteType | None:
    if arg_expr.type == "identifier":
        return locals.get(arg_expr.text.decode())

    return _concrete_type_from_expr(
        arg_expr,
        file_path=file_path,
        file_aliases=file_aliases,
        module_path=module_path,
        repo_root=repo_root,
        import_path_to_package=import_path_to_package,
        package_id_to_name=package_id_to_name,
        file_to_package_name=file_to_package_name,
        constructors=constructors,
        binding_candidates=binding_candidates,
        locals=locals,
    )


def _parse_new_call(
    expr: Node,
    file_path: str,
    file_aliases: dict[str, Import],
    import_path_to_package: dict[str, str],
    package_id_to_name: dict[str, str],
    file_to_package_name: dict[str, str],
) -> tuple[str, list[Node]] | None:
    if expr.type != "call_expression":
        return None

    func_node = _child_by_field(expr, "function")
    args_node = _child_by_field(expr, "arguments")
    if func_node is None:
        return None

    args = []
    if args_node is not None:
        args = [child for child in args_node.named_children if child.type != "comment"]

    package_name: str | None = None
    func_name: str | None = None

    if func_node.type == "identifier":
        func_name = func_node.text.decode()
        package_name = file_to_package_name.get(file_path)
    elif func_node.type == "selector_expression":
        field = _child_by_field(func_node, "field")
        operand = _child_by_field(func_node, "operand")
        if field is None or operand is None:
            return None
        func_name = field.text.decode()
        if operand.type != "identifier":
            return None
        alias = operand.text.decode()
        import_binding = file_aliases.get(alias)
        if import_binding is None:
            return None
        package_id = import_path_to_package.get(import_binding.imported_path)
        if package_id is None:
            return None
        package_name = package_id_to_name.get(package_id)

    if func_name is None or not func_name.startswith("New"):
        return None
    if package_name is None:
        return None

    return f"sym:{package_name}.{func_name}", args


def _import_id_for_package(
    file_path: str,
    file_aliases: dict[str, Import],
    package_id: str,
) -> str | None:
    imported_path = package_id.removeprefix("pkg:")
    for imp in file_aliases.values():
        if imp.imported_path == imported_path:
            return imp.id
    return None


def _merge_unique_bindings(
    binding_candidates: dict[tuple[str, str, str], list[FieldBinding]],
) -> list[FieldBinding]:
    merged: list[FieldBinding] = []
    for bindings in binding_candidates.values():
        if not bindings:
            continue
        first = bindings[0]
        if any(
            b.concrete_package_id != first.concrete_package_id
            or b.concrete_type != first.concrete_type
            or b.is_pointer != first.is_pointer
            for b in bindings[1:]
        ):
            continue
        merged.append(first)
    return merged
