"""TypeScript/JavaScript module path helpers."""

from __future__ import annotations

from pathlib import Path


def repo_root_from_key(repo_key: str) -> Path:
    path = Path(repo_key)
    return path if path.is_dir() else path.parent


def module_path_for_file(repo_root: Path, file_path: str) -> str:
    """Map a repo-relative .ts/.js file to a dotted module path."""
    file_path_obj = Path(file_path)
    absolute = (repo_root / file_path_obj).resolve()
    try:
        rel = absolute.relative_to(repo_root.resolve())
    except ValueError:
        rel = file_path_obj

    parts = list(rel.parts)
    if parts and parts[-1].endswith((".ts", ".js", ".tsx", ".jsx")):
        parts[-1] = Path(parts[-1]).stem
    if parts and parts[0] == "src":
        parts = parts[1:]
    if not parts:
        return "module"
    return ".".join(parts)


def _normalize_path_parts(parts: tuple[str, ...]) -> list[str]:
    normalized: list[str] = []
    for part in parts:
        if part == "..":
            if normalized:
                normalized.pop()
        elif part != ".":
            normalized.append(part)
    return normalized


def resolve_relative_import(from_file: str, import_spec: str) -> str:
    """Resolve a relative import spec to a dotted module path."""
    spec = import_spec.removesuffix(".ts").removesuffix(".js")
    if not spec.startswith("."):
        return spec.replace("/", ".")

    from_dir = Path(from_file).parent
    raw_parts = (from_dir / spec).parts
    parts = _normalize_path_parts(raw_parts)
    if parts and parts[0] == "src":
        parts = parts[1:]
    if not parts:
        return "module"
    leaf = parts[-1]
    if leaf.endswith((".ts", ".js")):
        leaf = Path(leaf).stem
    if len(parts) == 1:
        return leaf
    return ".".join(list(parts[:-1]) + [leaf])


def import_path_for_module(module_path: str) -> str:
    return module_path


def parse_dotted_type(type_text: str) -> tuple[str | None, str]:
    text = type_text.strip()
    if "." in text:
        alias, type_name = text.rsplit(".", 1)
        return alias, type_name
    return None, text
