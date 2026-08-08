"""Load local repos into a GraphIndex via language pipelines."""

from __future__ import annotations

from pathlib import Path

from repomagic.config import find_repo_root
from repomagic.query.graph import GraphIndex
from repomagic.stages.go.pipeline import run_go_pipeline
from repomagic.stages.python.pipeline import run_python_pipeline


def _repo_path(repo_key: str, *, repo_root: Path | None = None) -> Path:
    root = repo_root if repo_root is not None else find_repo_root()
    candidate = Path(repo_key)
    if candidate.is_absolute():
        return candidate
    return root / repo_key


def collect_go_files(repo_key: str, *, repo_root: Path | None = None) -> list[tuple[str, bytes]]:
    """Collect repo-relative Go source files under a repo key or path."""
    root = repo_root if repo_root is not None else find_repo_root()
    repo_path = _repo_path(repo_key, repo_root=root)
    if not repo_path.is_dir():
        msg = f"Repo path does not exist: {repo_path}"
        raise FileNotFoundError(msg)

    files: list[tuple[str, bytes]] = []
    for path in sorted(repo_path.rglob("*.go")):
        rel = path.relative_to(root).as_posix()
        files.append((rel, path.read_bytes()))
    if not files:
        msg = f"No Go files found under {repo_path}"
        raise FileNotFoundError(msg)
    return files


def collect_python_files(
    repo_key: str,
    *,
    repo_root: Path | None = None,
) -> list[tuple[str, bytes]]:
    """Collect repo-relative Python source files under a repo key or path."""
    root = repo_root if repo_root is not None else find_repo_root()
    repo_path = _repo_path(repo_key, repo_root=root)
    if not repo_path.is_dir():
        msg = f"Repo path does not exist: {repo_path}"
        raise FileNotFoundError(msg)

    files: list[tuple[str, bytes]] = []
    for path in sorted(repo_path.rglob("*.py")):
        rel = path.relative_to(root).as_posix()
        files.append((rel, path.read_bytes()))
    if not files:
        msg = f"No Python files found under {repo_path}"
        raise FileNotFoundError(msg)
    return files


def _detect_language(
    *,
    go_files: list[tuple[str, bytes]] | None,
    py_files: list[tuple[str, bytes]] | None,
    repo_key: str,
    repo_root: Path | None,
) -> str:
    if go_files is not None:
        return "go"
    if py_files is not None:
        return "python"
    repo_path = _repo_path(repo_key, repo_root=repo_root)
    if any(repo_path.rglob("*.go")):
        return "go"
    if any(repo_path.rglob("*.py")):
        return "python"
    msg = f"No Go or Python files found under {repo_path}"
    raise FileNotFoundError(msg)


def load_graph_index(
    repo_key: str,
    *,
    repo_root: Path | None = None,
    go_files: list[tuple[str, bytes]] | None = None,
    py_files: list[tuple[str, bytes]] | None = None,
) -> GraphIndex:
    """Run the language pipeline and build an in-memory graph index."""
    language = _detect_language(
        go_files=go_files,
        py_files=py_files,
        repo_key=repo_key,
        repo_root=repo_root,
    )
    if language == "go":
        sources = go_files if go_files is not None else collect_go_files(repo_key, repo_root=repo_root)
        _, bundle, resolve = run_go_pipeline(repo_key, sources)
    else:
        sources = (
            py_files if py_files is not None else collect_python_files(repo_key, repo_root=repo_root)
        )
        _, bundle, resolve = run_python_pipeline(repo_key, sources)
    return GraphIndex.from_pipeline(bundle, resolve)
