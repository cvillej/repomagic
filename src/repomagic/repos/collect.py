"""Collect source files from local repos for pipelines and ingest."""

from __future__ import annotations

from pathlib import Path

from repomagic.config import find_repo_root


def repo_path(repo_key: str, *, repo_root: Path | None = None) -> Path:
    root = repo_root if repo_root is not None else find_repo_root()
    candidate = Path(repo_key)
    if candidate.is_absolute():
        return candidate
    return root / repo_key


def collect_go_files(
    repo_key: str,
    *,
    repo_root: Path | None = None,
) -> list[tuple[str, bytes]]:
    """Collect repo-relative Go source files under a repo key or path."""
    root = repo_root if repo_root is not None else find_repo_root()
    resolved = repo_path(repo_key, repo_root=root)
    if not resolved.is_dir():
        msg = f"Repo path does not exist: {resolved}"
        raise FileNotFoundError(msg)

    files: list[tuple[str, bytes]] = []
    for path in sorted(resolved.rglob("*.go")):
        rel = path.relative_to(resolved).as_posix()
        files.append((rel, path.read_bytes()))
    if not files:
        msg = f"No Go files found under {resolved}"
        raise FileNotFoundError(msg)
    return files


def collect_python_files(
    repo_key: str,
    *,
    repo_root: Path | None = None,
) -> list[tuple[str, bytes]]:
    """Collect repo-relative Python source files under a repo key or path."""
    root = repo_root if repo_root is not None else find_repo_root()
    resolved = repo_path(repo_key, repo_root=root)
    if not resolved.is_dir():
        msg = f"Repo path does not exist: {resolved}"
        raise FileNotFoundError(msg)

    files: list[tuple[str, bytes]] = []
    for path in sorted(resolved.rglob("*.py")):
        rel = path.relative_to(resolved).as_posix()
        files.append((rel, path.read_bytes()))
    if not files:
        msg = f"No Python files found under {resolved}"
        raise FileNotFoundError(msg)
    return files


def collect_typescript_files(
    repo_key: str,
    *,
    repo_root: Path | None = None,
) -> list[tuple[str, bytes]]:
    """Collect repo-relative TypeScript/JavaScript source files under a repo key or path."""
    root = repo_root if repo_root is not None else find_repo_root()
    resolved = repo_path(repo_key, repo_root=root)
    if not resolved.is_dir():
        msg = f"Repo path does not exist: {resolved}"
        raise FileNotFoundError(msg)

    files: list[tuple[str, bytes]] = []
    for pattern in ("*.ts", "*.js", "*.tsx", "*.jsx"):
        for path in sorted(resolved.rglob(pattern)):
            rel = path.relative_to(resolved).as_posix()
            files.append((rel, path.read_bytes()))
    if not files:
        msg = f"No TypeScript/JavaScript files found under {resolved}"
        raise FileNotFoundError(msg)
    return files


def collect_java_files(
    repo_key: str,
    *,
    repo_root: Path | None = None,
) -> list[tuple[str, bytes]]:
    """Collect repo-relative Java source files under a repo key or path."""
    root = repo_root if repo_root is not None else find_repo_root()
    resolved = repo_path(repo_key, repo_root=root)
    if not resolved.is_dir():
        msg = f"Repo path does not exist: {resolved}"
        raise FileNotFoundError(msg)

    files: list[tuple[str, bytes]] = []
    for path in sorted(resolved.rglob("*.java")):
        rel = path.relative_to(resolved).as_posix()
        files.append((rel, path.read_bytes()))
    if not files:
        msg = f"No Java files found under {resolved}"
        raise FileNotFoundError(msg)
    return files


def detect_language(
    *,
    go_files: list[tuple[str, bytes]] | None,
    py_files: list[tuple[str, bytes]] | None,
    java_files: list[tuple[str, bytes]] | None,
    typescript_files: list[tuple[str, bytes]] | None,
    repo_key: str,
    repo_root: Path | None,
) -> str:
    if go_files is not None:
        return "go"
    if py_files is not None:
        return "python"
    if java_files is not None:
        return "java"
    if typescript_files is not None:
        return "typescript"
    resolved = repo_path(repo_key, repo_root=repo_root)
    if any(resolved.rglob("*.go")):
        return "go"
    if any(resolved.rglob("*.py")):
        return "python"
    if any(resolved.rglob("*.java")):
        return "java"
    if any(resolved.rglob("*.ts")) or any(resolved.rglob("*.js")):
        return "typescript"
    msg = f"No Go, Python, Java, or TypeScript/JavaScript files found under {resolved}"
    raise FileNotFoundError(msg)


def collect_repo_sources(
    repo_key: str,
    *,
    repo_root: Path | None = None,
) -> tuple[str, list[tuple[str, bytes]]]:
    """Detect language and collect source files for a repo key or path."""
    language = detect_language(
        go_files=None,
        py_files=None,
        java_files=None,
        typescript_files=None,
        repo_key=repo_key,
        repo_root=repo_root,
    )
    if language == "go":
        return language, collect_go_files(repo_key, repo_root=repo_root)
    if language == "python":
        return language, collect_python_files(repo_key, repo_root=repo_root)
    if language == "java":
        return language, collect_java_files(repo_key, repo_root=repo_root)
    return language, collect_typescript_files(repo_key, repo_root=repo_root)
