"""Java parse/extract/resolve pipeline and dispatch tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from repomagic.query import GraphIndex, load_graph_index
from repomagic.repos.collect import collect_java_files, detect_language
from repomagic.stages import Confidence, ResolutionMethod, run_java_pipeline

REPO_KEY = "java-fixture"

SAME_FILE_SOURCE = b"""\
package com.example;

public class Main {
    void run() {
        helper();
    }

    void helper() {
    }
}
"""

IMPORT_MAIN_SOURCE = b"""\
package com.example;

import com.other.Helper;

public class Main {
    void run() {
        Helper.process();
    }
}
"""

IMPORT_HELPER_SOURCE = b"""\
package com.other;

public class Helper {
    void process() {
    }
}
"""

FIELD_CONTROLLER_SOURCE = b"""\
package com.example;

import com.other.ArticleService;

public class ArticleRestController {
    private final ArticleService articleService;

    public ArticleRestController(ArticleService articleService) {
        this.articleService = articleService;
    }

    public void postArticle() {
        articleService.createNewArticle();
    }
}
"""

FIELD_SERVICE_SOURCE = b"""\
package com.other;

public class ArticleService {
    public void createNewArticle() {
    }
}
"""


@pytest.fixture
def java_fixture_dir(tmp_path: Path) -> Path:
    root = tmp_path / REPO_KEY
    (root / "com/example").mkdir(parents=True)
    (root / "com/other").mkdir(parents=True)
    (root / "com/example/Main.java").write_bytes(SAME_FILE_SOURCE)
    return root


@pytest.fixture
def java_import_fixture_dir(tmp_path: Path) -> Path:
    root = tmp_path / REPO_KEY
    (root / "com/example").mkdir(parents=True)
    (root / "com/other").mkdir(parents=True)
    (root / "com/example/Main.java").write_bytes(IMPORT_MAIN_SOURCE)
    (root / "com/other/Helper.java").write_bytes(IMPORT_HELPER_SOURCE)
    return root


def test_java_parse_units_have_language_java() -> None:
    files = [("Main.java", SAME_FILE_SOURCE)]
    parse_units, _, _ = run_java_pipeline(REPO_KEY, files)
    assert len(parse_units) == 1
    assert parse_units[0].language == "java"


def test_java_extract_finds_methods_and_call_sites() -> None:
    files = [("com/example/Main.java", SAME_FILE_SOURCE)]
    _, bundle, _ = run_java_pipeline(REPO_KEY, files)
    method_names = {symbol.name for symbol in bundle.symbols if symbol.kind.name == "METHOD"}
    assert method_names == {"run", "helper"}
    assert any(symbol.name == "Main" and symbol.kind.name == "TYPE" for symbol in bundle.symbols)
    assert any(call.callee_name == "helper" for call in bundle.call_sites)


def test_java_resolve_same_file_edge() -> None:
    files = [("com/example/Main.java", SAME_FILE_SOURCE)]
    _, bundle, result = run_java_pipeline(REPO_KEY, files)
    run_symbol = next(symbol for symbol in bundle.symbols if symbol.name == "run")
    helper_symbol = next(symbol for symbol in bundle.symbols if symbol.name == "helper")
    edge = next(
        resolved
        for resolved in result.edges
        if resolved.from_symbol_id == run_symbol.id
        and resolved.to_symbol_id == helper_symbol.id
    )
    assert edge.confidence == Confidence.CONFIDENT
    assert edge.method == ResolutionMethod.SAME_FILE_AST


def test_java_resolve_import_qualified_edge() -> None:
    files = [
        ("com/example/Main.java", IMPORT_MAIN_SOURCE),
        ("com/other/Helper.java", IMPORT_HELPER_SOURCE),
    ]
    _, bundle, result = run_java_pipeline(REPO_KEY, files)
    run_symbol = next(symbol for symbol in bundle.symbols if symbol.name == "run")
    process_symbol = next(
        symbol for symbol in bundle.symbols if symbol.qualified_name.endswith("Helper.process")
    )
    edge = next(
        resolved
        for resolved in result.edges
        if resolved.from_symbol_id == run_symbol.id
        and resolved.to_symbol_id == process_symbol.id
    )
    assert edge.confidence == Confidence.CONFIDENT
    assert edge.method == ResolutionMethod.IMPORT_RESOLVED


def test_java_resolve_field_type_edge() -> None:
    files = [
        ("com/example/ArticleRestController.java", FIELD_CONTROLLER_SOURCE),
        ("com/other/ArticleService.java", FIELD_SERVICE_SOURCE),
    ]
    _, bundle, result = run_java_pipeline(REPO_KEY, files)
    post_symbol = next(
        symbol for symbol in bundle.symbols if symbol.name == "postArticle"
    )
    create_symbol = next(
        symbol for symbol in bundle.symbols if symbol.name == "createNewArticle"
    )
    edge = next(
        resolved
        for resolved in result.edges
        if resolved.from_symbol_id == post_symbol.id
        and resolved.to_symbol_id == create_symbol.id
    )
    assert edge.confidence == Confidence.CONFIDENT
    assert edge.method == ResolutionMethod.IMPORT_RESOLVED


def test_java_extract_emits_field_symbols() -> None:
    files = [("com/example/ArticleRestController.java", FIELD_CONTROLLER_SOURCE)]
    _, bundle, _ = run_java_pipeline(REPO_KEY, files)
    field_symbols = [
        symbol for symbol in bundle.symbols if symbol.name == "articleService"
    ]
    assert len(field_symbols) == 1
    assert field_symbols[0].qualified_name == "ArticleService"
    method = next(symbol for symbol in bundle.symbols if symbol.name == "postArticle")
    assert method.receiver == "ArticleRestController"


def test_java_field_bindings_from_constructor() -> None:
    files = [
        ("com/example/ArticleRestController.java", FIELD_CONTROLLER_SOURCE),
        ("com/other/ArticleService.java", FIELD_SERVICE_SOURCE),
    ]
    _, bundle, _ = run_java_pipeline(REPO_KEY, files)
    binding = next(
        item
        for item in bundle.field_bindings
        if item.owner_type == "ArticleRestController" and item.field_name == "articleService"
    )
    assert binding.concrete_type == "ArticleService"
    assert binding.evidence.note.startswith("Spring constructor wiring")


R4_REPO = "eval/fixtures/r4-spring-slice"
R4_FIXTURE_ROOT = Path("eval/fixtures/r4-spring-slice")
R4_FILES = [
    "src/main/java/io/github/raeperd/realworld/application/article/ArticleRestController.java",
    "src/main/java/io/github/raeperd/realworld/domain/article/ArticleService.java",
    "src/main/java/io/github/raeperd/realworld/domain/article/ArticleRepository.java",
    "src/main/java/io/github/raeperd/realworld/domain/article/Article.java",
    "src/main/java/io/github/raeperd/realworld/application/user/UserRestController.java",
    "src/main/java/io/github/raeperd/realworld/domain/user/UserService.java",
    "src/main/java/io/github/raeperd/realworld/domain/user/UserRepository.java",
    "src/main/java/io/github/raeperd/realworld/domain/user/User.java",
    "src/main/java/io/github/raeperd/realworld/domain/user/Email.java",
]


@pytest.fixture
def r4_spring_index() -> GraphIndex:
    sources = [(path, (R4_FIXTURE_ROOT / path).read_bytes()) for path in R4_FILES]
    return load_graph_index(R4_REPO, java_files=sources)


def test_r4_field_bindings_emitted() -> None:
    sources = [(path, (R4_FIXTURE_ROOT / path).read_bytes()) for path in R4_FILES]
    _, bundle, _ = run_java_pipeline(R4_REPO, sources)
    bindings = bundle.field_bindings
    assert any(
        item.owner_type == "ArticleRestController" and item.field_name == "articleService"
        for item in bindings
    )
    assert any(
        item.owner_type == "ArticleService" and item.field_name == "articleRepository"
        for item in bindings
    )
    assert any(
        item.owner_type == "UserRestController" and item.field_name == "userService"
        for item in bindings
    )


def test_collect_java_files(java_fixture_dir: Path) -> None:
    files = collect_java_files(REPO_KEY, repo_root=java_fixture_dir.parent)
    paths = {path for path, _ in files}
    assert "com/example/Main.java" in paths


def test_detect_language_java(java_fixture_dir: Path) -> None:
    language = detect_language(
        go_files=None,
        py_files=None,
        java_files=None,
        typescript_files=None,
        repo_key=REPO_KEY,
        repo_root=java_fixture_dir.parent,
    )
    assert language == "java"


def test_load_graph_index_java_files(java_import_fixture_dir: Path) -> None:
    sources = [
        ("com/example/Main.java", IMPORT_MAIN_SOURCE),
        ("com/other/Helper.java", IMPORT_HELPER_SOURCE),
    ]
    index = load_graph_index(REPO_KEY, repo_root=java_import_fixture_dir.parent, java_files=sources)
    assert len(index.symbols_by_id) >= 2
    assert sum(len(edges) for edges in index.outgoing.values()) >= 1
