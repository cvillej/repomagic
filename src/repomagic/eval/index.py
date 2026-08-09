"""Build GraphIndex instances from eval case fixtures."""

from __future__ import annotations

from pathlib import Path

from repomagic.eval.loader import EvalCase
from repomagic.query import GraphIndex, load_graph_index


def read_fixture_sources(case: EvalCase, repo_root: Path) -> list[tuple[str, bytes]]:
    fixture_root = repo_root / case.fixture.repo_key
    sources: list[tuple[str, bytes]] = []
    for rel_path in case.fixture.files:
        full = fixture_root / rel_path
        sources.append((rel_path, full.read_bytes()))
    return sources


def build_index(case: EvalCase, repo_root: Path) -> GraphIndex:
    sources = read_fixture_sources(case, repo_root)
    language = case.fixture.language
    if language == "go":
        return load_graph_index(case.fixture.repo_key, go_files=sources)
    if language == "python":
        return load_graph_index(case.fixture.repo_key, py_files=sources)
    if language == "java":
        return load_graph_index(case.fixture.repo_key, java_files=sources)
    return load_graph_index(case.fixture.repo_key, typescript_files=sources)
