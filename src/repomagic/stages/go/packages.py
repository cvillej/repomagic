"""Go module and package path helpers."""

from __future__ import annotations

import re
from pathlib import Path

_MODULE_PATH_RE = re.compile(r"^module\s+(\S+)", re.MULTILINE)


def read_module_path(repo_key: str, file_path: str) -> str | None:
    """Return the module path from the nearest go.mod for file_path."""
    repo_root = Path(repo_key)
    start_dir = repo_root if repo_root.is_dir() else Path(file_path).parent
    current = start_dir if start_dir.is_dir() else Path(file_path).parent
    while True:
        go_mod = current / "go.mod"
        if go_mod.is_file():
            match = _MODULE_PATH_RE.search(go_mod.read_text(encoding="utf-8"))
            return match.group(1) if match else None
        parent = current.parent
        if parent == current:
            return None
        current = parent


def file_import_path(module_path: str, repo_root: Path, file_path: str) -> str:
    """Compute the Go import path for the package containing file_path."""
    file_path_obj = Path(file_path)
    file_dir = (
        (repo_root / file_path_obj).parent
        if not file_path_obj.is_absolute()
        else file_path_obj.parent
    )
    repo_root_resolved = repo_root.resolve()
    try:
        rel_dir = file_dir.resolve().relative_to(repo_root_resolved)
    except ValueError:
        rel_dir = Path()
    rel_str = rel_dir.as_posix()
    if rel_str in {"", "."}:
        return module_path
    return f"{module_path}/{rel_str}"


def repo_root_from_key(repo_key: str) -> Path:
    path = Path(repo_key)
    return path if path.is_dir() else path.parent


def parse_field_type(type_text: str) -> tuple[str | None, str, bool]:
    """Parse a field type expression into (import_alias, type_name, is_pointer)."""
    text = type_text.strip()
    is_pointer = text.startswith("*")
    if is_pointer:
        text = text[1:].strip()
    if "." in text:
        alias, type_name = text.split(".", 1)
        return alias, type_name, is_pointer
    return None, text, is_pointer
