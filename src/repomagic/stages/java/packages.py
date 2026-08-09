"""Java package and import path helpers."""

from __future__ import annotations

from pathlib import Path

from tree_sitter import Node


def repo_root_from_key(repo_key: str) -> Path:
    path = Path(repo_key)
    return path if path.is_dir() else path.parent


def package_name_from_root(root: Node) -> str:
    """Read the declared package name from a compilation unit root."""
    for child in root.named_children:
        if child.type != "package_declaration":
            continue
        scoped = _find_scoped_identifier(child)
        if scoped is not None:
            return _node_text(scoped)
    return ""


def qualified_class_name(package_name: str, class_name: str, member: str | None = None) -> str:
    base = f"{package_name}.{class_name}" if package_name else class_name
    if member is None:
        return base
    return f"{base}.{member}"


def qualified_method_name(package_name: str, class_name: str, method_name: str) -> str:
    return qualified_class_name(package_name, class_name, method_name)


def import_path_from_node(node: Node) -> str | None:
    if node.type == "scoped_identifier":
        return _node_text(node)
    if node.type == "identifier":
        return _node_text(node)
    if node.type == "asterisk":
        return None
    for child in node.named_children:
        path = import_path_from_node(child)
        if path is not None:
            return path
    return None


def import_alias(import_path: str) -> str:
    return import_path.rsplit(".", 1)[-1]


def parse_field_type(type_text: str) -> tuple[str | None, str, bool]:
    """Parse a Java field type into (import_alias, type_name, is_array)."""
    text = type_text.strip()
    is_array = text.endswith("[]")
    if is_array:
        text = text[:-2].strip()
    generic_idx = text.find("<")
    if generic_idx >= 0:
        text = text[:generic_idx].strip()
    if "." in text:
        alias, type_name = text.rsplit(".", 1)
        return alias, type_name, is_array
    return None, text, is_array


def package_id_for_class_import(import_path: str) -> str:
    """Map a fully qualified class import to its Java package id."""
    if "." in import_path:
        return f"pkg:{import_path.rsplit('.', 1)[0]}"
    return f"pkg:{import_path}"


def _find_scoped_identifier(node: Node) -> Node | None:
    for child in node.named_children:
        if child.type == "scoped_identifier":
            return child
        if child.type == "identifier":
            return child
    return None


def _node_text(node: Node) -> str:
    return node.text.decode()
