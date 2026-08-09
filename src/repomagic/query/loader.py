"""Load local repos into a GraphIndex via language pipelines."""

from __future__ import annotations

from pathlib import Path

from repomagic.query.graph import GraphIndex
from repomagic.repos.collect import (
    collect_go_files,
    collect_java_files,
    collect_python_files,
    collect_typescript_files,
    detect_language,
)
from repomagic.stages.go.pipeline import run_go_pipeline
from repomagic.stages.java.pipeline import run_java_pipeline
from repomagic.stages.python.pipeline import run_python_pipeline
from repomagic.stages.typescript.pipeline import run_typescript_pipeline

__all__ = [
    "collect_go_files",
    "collect_java_files",
    "collect_python_files",
    "collect_typescript_files",
    "load_graph_index",
]


def load_graph_index(
    repo_key: str,
    *,
    repo_root: Path | None = None,
    go_files: list[tuple[str, bytes]] | None = None,
    py_files: list[tuple[str, bytes]] | None = None,
    java_files: list[tuple[str, bytes]] | None = None,
    typescript_files: list[tuple[str, bytes]] | None = None,
) -> GraphIndex:
    """Run the language pipeline and build an in-memory graph index."""
    language = detect_language(
        go_files=go_files,
        py_files=py_files,
        java_files=java_files,
        typescript_files=typescript_files,
        repo_key=repo_key,
        repo_root=repo_root,
    )
    if language == "go":
        sources = go_files if go_files is not None else collect_go_files(repo_key, repo_root=repo_root)
        _, bundle, resolve = run_go_pipeline(repo_key, sources)
    elif language == "python":
        sources = (
            py_files if py_files is not None else collect_python_files(repo_key, repo_root=repo_root)
        )
        _, bundle, resolve = run_python_pipeline(repo_key, sources)
    elif language == "java":
        sources = (
            java_files if java_files is not None else collect_java_files(repo_key, repo_root=repo_root)
        )
        _, bundle, resolve = run_java_pipeline(repo_key, sources)
    else:
        sources = (
            typescript_files
            if typescript_files is not None
            else collect_typescript_files(repo_key, repo_root=repo_root)
        )
        _, bundle, resolve = run_typescript_pipeline(repo_key, sources)
    return GraphIndex.from_pipeline(bundle, resolve)
