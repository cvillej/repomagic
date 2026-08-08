"""Load local Go repos into a GraphIndex via the Go pipeline."""

from __future__ import annotations

from pathlib import Path

from repomagic.config import find_repo_root
from repomagic.query.graph import GraphIndex
from repomagic.stages.go.pipeline import run_go_pipeline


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


def load_graph_index(
    repo_key: str,
    *,
    repo_root: Path | None = None,
    go_files: list[tuple[str, bytes]] | None = None,
) -> GraphIndex:
    """Run the Go pipeline and build an in-memory graph index."""
    sources = go_files if go_files is not None else collect_go_files(repo_key, repo_root=repo_root)
    _, bundle, resolve = run_go_pipeline(repo_key, sources)
    return GraphIndex.from_pipeline(bundle, resolve)
