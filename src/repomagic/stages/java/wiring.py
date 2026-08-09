"""Java Spring constructor wiring — FieldBinding from ctor param assignments."""

from __future__ import annotations

from tree_sitter import Node

from repomagic.stages.java.ast_store import DEFAULT_AST_STORE, AstStore
from repomagic.stages.java.packages import (
    package_id_for_class_import,
    package_name_from_root,
    qualified_class_name,
)
from repomagic.stages.ir import (
    ExtractBundle,
    FieldBinding,
    FieldBindingEvidence,
    Import,
    ParseUnit,
)


def build_field_bindings(
    repo_key: str,
    parse_units: list[ParseUnit],
    bundle: ExtractBundle,
    *,
    ast_store: AstStore | None = None,
) -> list[FieldBinding]:
    """Derive Spring-style constructor field bindings from this.field = param assignments."""
    store = ast_store if ast_store is not None else DEFAULT_AST_STORE

    alias_by_file: dict[str, dict[str, Import]] = {}
    for imp in bundle.imports:
        if imp.alias and not imp.is_blank:
            alias_by_file.setdefault(imp.file, {})[imp.alias] = imp

    import_path_to_package: dict[str, str] = {}
    for package in bundle.packages:
        if package.module_path:
            import_path_to_package[package.module_path] = package.id

    bindings: list[FieldBinding] = []
    seen: set[tuple[str, str, str]] = set()

    for parse_unit in parse_units:
        stored = store.get(parse_unit.parse_unit_id)
        root = stored.tree.root_node
        file_path = parse_unit.file
        package_name = package_name_from_root(root)
        package_id = _package_id_for_file(bundle, file_path)
        if package_id is None:
            continue

        file_aliases = alias_by_file.get(file_path, {})

        for type_node in _walk_type_declarations(root):
            if type_node.type != "class_declaration":
                continue
            owner_type = _type_name(type_node)
            if owner_type is None:
                continue
            body = _type_body(type_node)
            if body is None:
                continue

            field_types = _field_types_by_name(body)
            for ctor in _walk_constructors(body):
                ctor_symbol_id = f"sym:{qualified_class_name(package_name, owner_type)}.<init>"
                param_types = _formal_parameter_types(ctor)
                for field_name, param_name in _constructor_assignments(ctor):
                    if field_name not in field_types:
                        continue
                    param_type = param_types.get(param_name)
                    if param_type is None:
                        continue
                    concrete = _resolve_type_binding(
                        param_type,
                        package_id=package_id,
                        package_name=package_name,
                        file_aliases=file_aliases,
                        import_path_to_package=import_path_to_package,
                    )
                    if concrete is None:
                        continue
                    concrete_package_id, concrete_type = concrete
                    key = (package_id, owner_type, field_name)
                    if key in seen:
                        continue
                    seen.add(key)
                    bindings.append(
                        FieldBinding(
                            owner_package_id=package_id,
                            owner_type=owner_type,
                            field_name=field_name,
                            concrete_package_id=concrete_package_id,
                            concrete_type=concrete_type,
                            is_pointer=False,
                            evidence=FieldBindingEvidence(
                                constructor_symbol_id=ctor_symbol_id,
                                import_id=_import_id_for_type(
                                    param_type, file_aliases=file_aliases
                                ),
                                note=(
                                    f"Spring constructor wiring: {owner_type}.{field_name} "
                                    f"<- {param_name}:{param_type}"
                                ),
                            ),
                        )
                    )
    return bindings


def _package_id_for_file(bundle: ExtractBundle, file_path: str) -> str | None:
    for package in bundle.packages:
        if package.file == file_path:
            return package.id
    return None


def _resolve_type_binding(
    type_text: str,
    *,
    package_id: str,
    package_name: str,
    file_aliases: dict[str, Import],
    import_path_to_package: dict[str, str],
) -> tuple[str, str] | None:
    text = type_text.strip()
    generic_idx = text.find("<")
    if generic_idx >= 0:
        text = text[:generic_idx].strip()
    if "." in text:
        _, type_name = text.rsplit(".", 1)
        return package_id, type_name
    import_binding = file_aliases.get(text)
    if import_binding is not None:
        module = import_binding.imported_path.rsplit(".", 1)[0]
        bound_package = import_path_to_package.get(module)
        if bound_package is None:
            bound_package = package_id_for_class_import(import_binding.imported_path)
        type_name = import_binding.imported_path.rsplit(".", 1)[-1]
        return bound_package, type_name
    return package_id, text


def _import_id_for_type(type_text: str, *, file_aliases: dict[str, Import]) -> str | None:
    text = type_text.strip()
    generic_idx = text.find("<")
    if generic_idx >= 0:
        text = text[:generic_idx].strip()
    if "." in text:
        return None
    import_binding = file_aliases.get(text)
    return import_binding.id if import_binding is not None else None


def _field_types_by_name(type_body: Node) -> dict[str, str]:
    field_types: dict[str, str] = {}
    for child in type_body.named_children:
        if child.type != "field_declaration":
            continue
        type_node = _child_by_field(child, "type")
        if type_node is None:
            continue
        type_text = _node_text(type_node)
        for declarator in child.named_children:
            if declarator.type != "variable_declarator":
                continue
            name_node = _child_by_field(declarator, "name")
            if name_node is None:
                continue
            field_types[_node_text(name_node)] = type_text
    return field_types


def _formal_parameter_types(constructor: Node) -> dict[str, str]:
    params: dict[str, str] = {}
    formal = _child_by_field(constructor, "parameters")
    if formal is None:
        for child in constructor.named_children:
            if child.type == "formal_parameters":
                formal = child
                break
    if formal is None:
        return params
    for param in formal.named_children:
        if param.type != "formal_parameter":
            continue
        type_node = _child_by_field(param, "type")
        name_node = _child_by_field(param, "name")
        if type_node is None or name_node is None:
            continue
        params[_node_text(name_node)] = _node_text(type_node)
    return params


def _constructor_assignments(constructor: Node) -> list[tuple[str, str]]:
    assignments: list[tuple[str, str]] = []
    body = _child_by_field(constructor, "body")
    if body is None:
        for child in constructor.named_children:
            if child.type == "constructor_body":
                body = child
                break
    if body is None:
        return assignments
    for stmt in body.named_children:
        if stmt.type != "expression_statement":
            continue
        expr = stmt.named_children[0] if stmt.named_children else None
        if expr is None or expr.type != "assignment_expression":
            continue
        left = _child_by_field(expr, "left")
        right = _child_by_field(expr, "right")
        if left is None or right is None:
            continue
        if left.type != "field_access":
            continue
        this_node = _child_by_field(left, "object")
        field_node = _child_by_field(left, "field")
        if this_node is None or field_node is None:
            continue
        if this_node.type != "this":
            continue
        if right.type != "identifier":
            continue
        assignments.append((_node_text(field_node), _node_text(right)))
    return assignments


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


def _walk_constructors(type_body: Node) -> list[Node]:
    return [child for child in type_body.named_children if child.type == "constructor_declaration"]


def _type_name(type_node: Node) -> str | None:
    name_node = _child_by_field(type_node, "name")
    if name_node is None:
        for child in type_node.named_children:
            if child.type == "identifier":
                return _node_text(child)
        return None
    return _node_text(name_node)


def _child_by_field(node: Node, field_name: str) -> Node | None:
    return node.child_by_field_name(field_name)


def _node_text(node: Node) -> str:
    return node.text.decode()
