"""Python module path helpers."""

from __future__ import annotations

from pathlib import Path


def repo_root_from_key(repo_key: str) -> Path:
    path = Path(repo_key)
    return path if path.is_dir() else path.parent


def module_path_for_file(repo_root: Path, file_path: str) -> str:
    """Map a repo-relative .py file to a dotted module path."""
    file_path_obj = Path(file_path)
    absolute = (repo_root / file_path_obj).resolve()
    try:
        rel = absolute.relative_to(repo_root.resolve())
    except ValueError:
        rel = file_path_obj

    parts = list(rel.parts)
    if parts and parts[-1].endswith(".py"):
        parts[-1] = parts[-1][:-3]
    if parts and parts[-1] == "__init__":
        parts.pop()

    module_parts = parts
    if module_parts and module_parts[0] == "backend":
        module_parts = module_parts[1:]
    if module_parts and module_parts[0] == "app":
        module_parts = module_parts[1:]

    if not module_parts:
        return "app"
    return "app." + ".".join(module_parts)


def import_path_for_module(module_path: str) -> str:
    """Normalize import path used in Import.imported_path."""
    return module_path


def parse_dotted_type(type_text: str) -> tuple[str | None, str]:
    """Parse a type expression into (import_alias, type_name)."""
    text = type_text.strip()
    if "." in text:
        alias, type_name = text.rsplit(".", 1)
        return alias, type_name
    return None, text
