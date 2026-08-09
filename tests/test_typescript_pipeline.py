"""TypeScript/JavaScript parse/extract/resolve pipeline and dispatch tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from repomagic.query import GraphIndex, load_graph_index
from repomagic.repos.collect import collect_typescript_files, detect_language
from repomagic.stages import Confidence, ResolutionMethod, run_typescript_pipeline

REPO_KEY = "typescript-fixture"

SAME_FILE_SOURCE = b"""\
export function runHelper() {
  helper();
}

function helper() {
}
"""

IMPORT_MAIN_SOURCE = b"""\
import { processItem } from './helper';

export function runMain() {
  processItem();
}
"""

IMPORT_HELPER_SOURCE = b"""\
export function processItem() {
}
"""


@pytest.fixture
def ts_fixture_dir(tmp_path: Path) -> Path:
    root = tmp_path / REPO_KEY
    root.mkdir(parents=True)
    (root / "main.ts").write_bytes(SAME_FILE_SOURCE)
    return root


@pytest.fixture
def ts_import_fixture_dir(tmp_path: Path) -> Path:
    root = tmp_path / REPO_KEY
    root.mkdir(parents=True)
    (root / "main.ts").write_bytes(IMPORT_MAIN_SOURCE)
    (root / "helper.ts").write_bytes(IMPORT_HELPER_SOURCE)
    return root


def test_typescript_parse_units_have_language_typescript() -> None:
    files = [("main.ts", SAME_FILE_SOURCE)]
    parse_units, _, _ = run_typescript_pipeline(REPO_KEY, files)
    assert len(parse_units) == 1
    assert parse_units[0].language == "typescript"


def test_typescript_extract_finds_functions_and_call_sites() -> None:
    files = [("main.ts", SAME_FILE_SOURCE)]
    _, bundle, _ = run_typescript_pipeline(REPO_KEY, files)
    names = {symbol.name for symbol in bundle.symbols}
    assert names == {"runHelper", "helper"}
    assert any(call.callee_name == "helper" for call in bundle.call_sites)


def test_typescript_resolve_same_file_edge() -> None:
    files = [("main.ts", SAME_FILE_SOURCE)]
    _, bundle, result = run_typescript_pipeline(REPO_KEY, files)
    run_symbol = next(symbol for symbol in bundle.symbols if symbol.name == "runHelper")
    helper_symbol = next(symbol for symbol in bundle.symbols if symbol.name == "helper")
    edge = next(
        resolved
        for resolved in result.edges
        if resolved.from_symbol_id == run_symbol.id and resolved.to_symbol_id == helper_symbol.id
    )
    assert edge.confidence == Confidence.CONFIDENT
    assert edge.method == ResolutionMethod.SAME_FILE_AST


def test_typescript_resolve_import_edge() -> None:
    files = [
        ("main.ts", IMPORT_MAIN_SOURCE),
        ("helper.ts", IMPORT_HELPER_SOURCE),
    ]
    _, bundle, result = run_typescript_pipeline(REPO_KEY, files)
    run_symbol = next(symbol for symbol in bundle.symbols if symbol.name == "runMain")
    process_symbol = next(symbol for symbol in bundle.symbols if symbol.name == "processItem")
    edge = next(
        resolved
        for resolved in result.edges
        if resolved.from_symbol_id == run_symbol.id and resolved.to_symbol_id == process_symbol.id
    )
    assert edge.confidence == Confidence.CONFIDENT
    assert edge.method == ResolutionMethod.IMPORT_RESOLVED


R5_REPO = "eval/fixtures/r5-express-slice"
R5_FILES = [
    "src/app/routes/article/article.controller.ts",
    "src/app/routes/article/article.service.ts",
    "src/app/routes/decoy/decoy.service.ts",
    "src/prisma/prisma-client.ts",
]
R5_FIXTURE_ROOT = Path("eval/fixtures/r5-express-slice")


@pytest.fixture
def r5_express_index() -> GraphIndex:
    sources = [(path, (R5_FIXTURE_ROOT / path).read_bytes()) for path in R5_FILES]
    return load_graph_index(R5_REPO, typescript_files=sources)


def test_r5_express_entry_and_prisma_sink() -> None:
    sources = [(path, (R5_FIXTURE_ROOT / path).read_bytes()) for path in R5_FILES[:3]]
    _, bundle, _ = run_typescript_pipeline(R5_REPO, sources)
    assert any(entry.heuristic == "express_router_method" for entry in bundle.entry_candidates)
    assert any(sink.heuristic == "prisma_client_method" for sink in bundle.sink_candidates)


def test_collect_typescript_files(ts_fixture_dir: Path) -> None:
    files = collect_typescript_files(REPO_KEY, repo_root=ts_fixture_dir.parent)
    paths = {path for path, _ in files}
    assert "main.ts" in paths


def test_detect_language_typescript(ts_fixture_dir: Path) -> None:
    language = detect_language(
        go_files=None,
        py_files=None,
        java_files=None,
        typescript_files=None,
        repo_key=REPO_KEY,
        repo_root=ts_fixture_dir.parent,
    )
    assert language == "typescript"


def test_load_graph_index_typescript_files(ts_import_fixture_dir: Path) -> None:
    sources = [
        ("main.ts", IMPORT_MAIN_SOURCE),
        ("helper.ts", IMPORT_HELPER_SOURCE),
    ]
    index = load_graph_index(
        REPO_KEY,
        repo_root=ts_import_fixture_dir.parent,
        typescript_files=sources,
    )
    assert len(index.symbols_by_id) >= 2
    assert sum(len(edges) for edges in index.outgoing.values()) >= 1
