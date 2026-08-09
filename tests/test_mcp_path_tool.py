"""Integration tests for MCP path / callers / callees query (P3 scope 21)."""

from __future__ import annotations

from pathlib import Path

import pytest

from repomagic.mcp.contract import (
    CalleesRequest,
    CallersRequest,
    PathRequest,
    SymbolRef,
)
from repomagic.query import GraphIndex, load_graph_index, query_callees, query_callers, query_path
from repomagic.stages import (
    Confidence,
    EdgeEvidence,
    ResolutionMethod,
    ResolvedEdge,
    run_go_pipeline,
)
from repomagic.stages.ir import Location, SinkKind

CONTROL_REPO = "eval/fixtures/same-file-chain"
CONTROL_FILE = "eval/fixtures/same-file-chain/chain.go"

R2_REPO = "eval/fixtures/r2-slice"
R2_FILES = [
    "internal/postgresql/task.go",
    "internal/postgresql/db/tasks.sql.go",
    "internal/rest/task_handler.go",
    "internal/elasticsearch/task.go",
]
R2_WIRED_FILES = [
    *R2_FILES,
    "internal/service/task.go",
    "cmd/rest-server/main.go",
]
R2_CONFIG_FILES = [
    "internal/envvar/envvar.go",
    "cmd/internal/postgresql.go",
    "cmd/rest-server/main.go",
]
R2_FIXTURE_ROOT = Path("eval/fixtures/r2-slice")

R1_REPO = "eval/fixtures/r1-fastapi-slice"
R1_CONFIG_FILES = [
    "backend/app/api/deps.py",
    "backend/app/api/routes/login.py",
    "backend/app/api/routes/items.py",
    "backend/app/crud.py",
    "backend/app/core/security.py",
    "backend/app/core/config.py",
    "backend/app/core/db.py",
]
R1_FIXTURE_ROOT = Path("eval/fixtures/r1-fastapi-slice")

CHI_REPO = "eval/fixtures/chi-sqlx-slice"
CHI_FILES = [
    "internal/handler/handler.go",
    "internal/handler/service.go",
    "internal/handler/register.go",
    "internal/store/store.go",
    "internal/domain/book/usecase/book.go",
    "internal/domain/book/usecase/usecase.go",
    "internal/domain/book/usecase/writer.go",
    "internal/domain/book/usecase/reader.go",
    "internal/domain/book/repository/repository.go",
    "cmd/server/main.go",
]
CHI_FIXTURE_ROOT = Path("eval/fixtures/chi-sqlx-slice")

R4_REPO = "eval/fixtures/r4-spring-slice"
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
R4_FIXTURE_ROOT = Path("eval/fixtures/r4-spring-slice")

R5_REPO = "eval/fixtures/r5-express-slice"
R5_FILES = [
    "src/app/routes/article/article.controller.ts",
    "src/app/routes/article/article.service.ts",
    "src/app/routes/decoy/decoy.service.ts",
    "src/prisma/prisma-client.ts",
]
R5_FIXTURE_ROOT = Path("eval/fixtures/r5-express-slice")

R6_REPO = "eval/fixtures/r6-express-slice"
R6_FILES = [
    "routes/api/articles.js",
    "routes/auth.js",
    "models/Article.js",
]
R6_FIXTURE_ROOT = Path("eval/fixtures/r6-express-slice")


@pytest.fixture
def control_index() -> GraphIndex:
    source = Path(CONTROL_FILE).read_bytes()
    return load_graph_index(CONTROL_REPO, go_files=[(CONTROL_FILE, source)])


@pytest.fixture
def r2_index() -> GraphIndex:
    sources = [(path, (R2_FIXTURE_ROOT / path).read_bytes()) for path in R2_FILES]
    return load_graph_index(R2_REPO, go_files=sources)


def test_control_path_hit_clean(control_index: GraphIndex) -> None:
    request = PathRequest(
        repo=CONTROL_REPO,
        entry=SymbolRef(
            location=Location(file="chain.go", start_line=6, symbol="Entry"),
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=8,
        max_paths=5,
    )
    result = query_path(control_index, request)

    assert len(result.paths) == 1
    path = result.paths[0]
    assert len(path.hops) == 2
    assert path.hops[0].from_.symbol == "Entry"
    assert path.hops[0].to.symbol == "Mid"
    assert path.hops[0].confidence == Confidence.CONFIDENT
    assert path.hops[0].method == ResolutionMethod.SAME_FILE_AST
    assert path.hops[1].from_.symbol == "Mid"
    assert path.hops[1].to.symbol == "SinkDB"
    assert path.hops[1].confidence == Confidence.CONFIDENT
    assert path.sink is not None
    assert path.sink.kind == SinkKind.DB
    assert path.sink.location.symbol == "SinkDB"
    assert result.unresolved == []


def test_control_callers_and_callees(control_index: GraphIndex) -> None:
    mid_ref = SymbolRef(
        location=Location(file="chain.go", start_line=11, symbol="Mid"),
    )

    callers = query_callers(
        control_index,
        CallersRequest(repo=CONTROL_REPO, symbol=mid_ref, min_confidence=Confidence.CONFIDENT, limit=10),
    )
    assert len(callers.edges) == 1
    assert callers.edges[0].from_.symbol == "Entry"
    assert callers.edges[0].to.symbol == "Mid"
    assert callers.edges[0].confidence == Confidence.CONFIDENT

    callees = query_callees(
        control_index,
        CalleesRequest(repo=CONTROL_REPO, symbol=mid_ref, min_confidence=Confidence.CONFIDENT, limit=10),
    )
    assert len(callees.edges) == 1
    assert callees.edges[0].from_.symbol == "Mid"
    assert callees.edges[0].to.symbol == "SinkDB"
    assert callees.edges[0].confidence == Confidence.CONFIDENT


def test_hypothesis_filter_excludes_without_flag(control_index: GraphIndex) -> None:
    hypothesis_edge = ResolvedEdge(
        from_symbol_id="sym:samefilechain.Entry",
        to_symbol_id="sym:samefilechain.SinkDB",
        call_site_id="cs:eval/fixtures/same-file-chain/chain.go:7",
        confidence=Confidence.HYPOTHESIS,
        method=ResolutionMethod.NAME_HEURISTIC,
        evidence=EdgeEvidence(
            call_site_id="cs:eval/fixtures/same-file-chain/chain.go:7",
            note="Synthetic hypothesis hop for filter test",
        ),
    )
    source = Path(CONTROL_FILE).read_bytes()
    _, bundle, resolve = run_go_pipeline(CONTROL_REPO, [(CONTROL_FILE, source)])
    index = GraphIndex.from_pipeline(bundle, resolve, extra_edges=[hypothesis_edge])

    request = PathRequest(
        repo=CONTROL_REPO,
        entry=SymbolRef(
            location=Location(file="chain.go", start_line=6, symbol="Entry"),
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=4,
        max_paths=5,
    )
    result = query_path(index, request)

    assert len(result.paths) == 1
    assert len(result.paths[0].hops) == 2
    assert all(hop.confidence == Confidence.CONFIDENT for hop in result.paths[0].hops)


def test_hypothesis_filter_includes_with_flag(control_index: GraphIndex) -> None:
    hypothesis_edge = ResolvedEdge(
        from_symbol_id="sym:samefilechain.Entry",
        to_symbol_id="sym:samefilechain.SinkDB",
        call_site_id="cs:eval/fixtures/same-file-chain/chain.go:7",
        confidence=Confidence.HYPOTHESIS,
        method=ResolutionMethod.NAME_HEURISTIC,
        evidence=EdgeEvidence(
            call_site_id="cs:eval/fixtures/same-file-chain/chain.go:7",
            note="Synthetic hypothesis hop for filter test",
        ),
    )
    source = Path(CONTROL_FILE).read_bytes()
    _, bundle, resolve = run_go_pipeline(CONTROL_REPO, [(CONTROL_FILE, source)])
    index = GraphIndex.from_pipeline(bundle, resolve, extra_edges=[hypothesis_edge])

    request = PathRequest(
        repo=CONTROL_REPO,
        entry=SymbolRef(
            location=Location(file="chain.go", start_line=6, symbol="Entry"),
        ),
        toward=["db"],
        include_hypotheses=True,
        max_hops=2,
        max_paths=5,
    )
    result = query_path(index, request)

    direct_paths = [path for path in result.paths if len(path.hops) == 1]
    assert direct_paths
    assert direct_paths[0].hops[0].confidence == Confidence.HYPOTHESIS
    assert direct_paths[0].hops[0].method == ResolutionMethod.NAME_HEURISTIC


@pytest.fixture
def r2_wired_index() -> GraphIndex:
    sources = [(path, (R2_FIXTURE_ROOT / path).read_bytes()) for path in R2_WIRED_FILES]
    return load_graph_index(R2_REPO, go_files=sources)


def test_r2_honest_partial_from_create_task(r2_index: GraphIndex) -> None:
    request = PathRequest(
        repo=R2_REPO,
        entry=SymbolRef(
            qualified_name="rest.TaskHandler.CreateTask",
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path(r2_index, request)

    for path in result.paths:
        for hop in path.hops:
            assert hop.confidence == Confidence.CONFIDENT
            assert hop.method != ResolutionMethod.NAME_HEURISTIC
            if hop.to.symbol is not None:
                assert "elasticsearch" not in hop.to.symbol.lower()
                assert "kafka" not in hop.to.symbol.lower()

    assert result.unresolved
    interface_unresolved = [
        item
        for item in result.unresolved
        if "TaskService" in (item.note or "") or item.reason == "framework_opaque"
    ]
    assert interface_unresolved


def test_r2_hypothesis_mode_includes_elasticsearch_hop(r2_index: GraphIndex) -> None:
    request = CalleesRequest(
        repo=R2_REPO,
        symbol=SymbolRef(
            qualified_name="rest.TaskHandler.CreateTask",
        ),
        min_confidence=Confidence.HYPOTHESIS,
        limit=20,
    )
    result = query_callees(r2_index, request)

    hypothesis_edges = [
        edge
        for edge in result.edges
        if edge.method == ResolutionMethod.NAME_HEURISTIC
    ]
    assert hypothesis_edges
    assert any(
        edge.confidence == Confidence.HYPOTHESIS
        and edge.to.file is not None
        and "elasticsearch" in edge.to.file
        for edge in hypothesis_edges
    )
    assert all(
        not (
            edge.confidence == Confidence.CONFIDENT
            and edge.method == ResolutionMethod.NAME_HEURISTIC
        )
        for edge in result.edges
    )


def test_r2_wired_create_path_hit_clean(r2_wired_index: GraphIndex) -> None:
    request = PathRequest(
        repo=R2_REPO,
        entry=SymbolRef(
            qualified_name="rest.TaskHandler.CreateTask",
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path(r2_wired_index, request)

    assert result.paths
    best_path = max(result.paths, key=lambda path: len(path.hops))
    assert len(best_path.hops) >= 3
    hop_targets = [hop.to.symbol for hop in best_path.hops]
    assert "Create" in (hop_targets[0] or "")
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.DB
    assert best_path.sink.location.symbol is not None
    assert "InsertTask" in best_path.sink.location.symbol

    for path in result.paths:
        for hop in path.hops:
            assert hop.confidence == Confidence.CONFIDENT
            assert hop.method != ResolutionMethod.NAME_HEURISTIC
            if hop.to.symbol is not None:
                assert "elasticsearch" not in hop.to.symbol.lower()
                assert "kafka" not in hop.to.symbol.lower()

    interface_unresolved = [
        item
        for item in result.unresolved
        if "TaskService" in (item.note or "") or "TaskRepository" in (item.note or "")
    ]
    assert interface_unresolved == []


def test_r2_wired_delete_path_hit_clean(r2_wired_index: GraphIndex) -> None:
    request = PathRequest(
        repo=R2_REPO,
        entry=SymbolRef(
            qualified_name="rest.TaskHandler.DeleteTask",
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path(r2_wired_index, request)

    assert result.paths
    best_path = max(result.paths, key=lambda path: len(path.hops))
    assert len(best_path.hops) >= 3
    hop_targets = [hop.to.symbol for hop in best_path.hops]
    assert "Delete" in (hop_targets[0] or "")
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.DB
    assert best_path.sink.location.symbol is not None
    assert "DeleteTask" in best_path.sink.location.symbol

    for path in result.paths:
        for hop in path.hops:
            assert hop.confidence == Confidence.CONFIDENT
            assert hop.method != ResolutionMethod.NAME_HEURISTIC
            if hop.to.symbol is not None:
                assert "elasticsearch" not in hop.to.symbol.lower()
                assert "kafka" not in hop.to.symbol.lower()
                assert "InsertTask" not in hop.to.symbol
                assert "Create" not in hop.to.symbol
        if path.sink is not None and path.sink.location.symbol is not None:
            assert "InsertTask" not in path.sink.location.symbol
            assert "Create" not in path.sink.location.symbol

    interface_unresolved = [
        item
        for item in result.unresolved
        if "TaskService" in (item.note or "") or "TaskRepository" in (item.note or "")
    ]
    assert interface_unresolved == []


@pytest.fixture
def chi_wired_index() -> GraphIndex:
    sources = [(path, (CHI_FIXTURE_ROOT / path).read_bytes()) for path in CHI_FILES]
    return load_graph_index(CHI_REPO, go_files=sources)


@pytest.fixture
def r2_config_index() -> GraphIndex:
    sources = [(path, (R2_FIXTURE_ROOT / path).read_bytes()) for path in R2_CONFIG_FILES]
    return load_graph_index(R2_REPO, go_files=sources)


@pytest.fixture
def r1_config_index() -> GraphIndex:
    sources = [(path, (R1_FIXTURE_ROOT / path).read_bytes()) for path in R1_CONFIG_FILES]
    return load_graph_index(R1_REPO, py_files=sources)


def test_chi_create_path_hit_clean(chi_wired_index: GraphIndex) -> None:
    request = PathRequest(
        repo=CHI_REPO,
        entry=SymbolRef(
            qualified_name="handler.Handler.Create",
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path(chi_wired_index, request)

    assert result.paths
    best_path = max(result.paths, key=lambda path: len(path.hops))
    assert len(best_path.hops) == 3
    hop_targets = [hop.to.symbol for hop in best_path.hops]
    assert "Create" in (hop_targets[0] or "")
    assert "Create" in (hop_targets[1] or "")
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.DB
    assert best_path.sink.location.symbol is not None
    assert "InsertBook" in best_path.sink.location.symbol

    for path in result.paths:
        for hop in path.hops:
            assert hop.confidence == Confidence.CONFIDENT
            assert hop.method != ResolutionMethod.NAME_HEURISTIC
            if hop.to.symbol is not None:
                assert "entBookCreate" not in hop.to.symbol

    interface_unresolved = [
        item
        for item in result.unresolved
        if "BookCreator" in (item.note or "")
        or "BookWriter" in (item.note or "")
        or "BookUseCase" in (item.note or "")
        or "BookRepository" in (item.note or "")
    ]
    assert interface_unresolved == []


def test_chi_get_path_hit_clean(chi_wired_index: GraphIndex) -> None:
    request = PathRequest(
        repo=CHI_REPO,
        entry=SymbolRef(
            qualified_name="handler.Handler.Get",
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path(chi_wired_index, request)

    assert result.paths
    best_path = max(result.paths, key=lambda path: len(path.hops))
    assert len(best_path.hops) == 3
    hop_targets = [hop.to.symbol for hop in best_path.hops]
    assert "Read" in (hop_targets[0] or "")
    assert "Read" in (hop_targets[1] or "")
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.DB
    assert best_path.sink.location.symbol is not None
    assert "SelectBookByID" in best_path.sink.location.symbol

    for path in result.paths:
        for hop in path.hops:
            assert hop.confidence == Confidence.CONFIDENT
            assert hop.method != ResolutionMethod.NAME_HEURISTIC
            if hop.to.symbol is not None:
                assert "InsertBook" not in hop.to.symbol
                assert "entBookCreate" not in hop.to.symbol
        if path.sink is not None and path.sink.location.symbol is not None:
            assert "InsertBook" not in path.sink.location.symbol
            assert "entBookCreate" not in path.sink.location.symbol

    interface_unresolved = [
        item
        for item in result.unresolved
        if "BookCreator" in (item.note or "")
        or "BookWriter" in (item.note or "")
        or "BookReader" in (item.note or "")
        or "BookUseCase" in (item.note or "")
        or "BookRepository" in (item.note or "")
    ]
    assert interface_unresolved == []


def test_r2_config_path_hit_clean(r2_config_index: GraphIndex) -> None:
    request = PathRequest(
        repo=R2_REPO,
        entry=SymbolRef(qualified_name="main.run"),
        toward=["config"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path(r2_config_index, request)

    assert result.paths
    best_path = max(result.paths, key=lambda path: len(path.hops))
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.CONFIG
    assert best_path.sink.location.symbol is not None
    assert "NewPostgreSQL" in best_path.sink.location.symbol

    for path in result.paths:
        for hop in path.hops:
            assert hop.confidence == Confidence.CONFIDENT
            assert hop.method != ResolutionMethod.NAME_HEURISTIC


def test_r2_config_db_open_path_hit_clean(r2_config_index: GraphIndex) -> None:
    request = PathRequest(
        repo=R2_REPO,
        entry=SymbolRef(qualified_name="main.run"),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path(r2_config_index, request)

    assert result.paths
    best_path = max(result.paths, key=lambda path: len(path.hops))
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.DB
    assert best_path.sink.location.symbol is not None
    assert "NewPostgreSQL" in best_path.sink.location.symbol

    for path in result.paths:
        for hop in path.hops:
            assert hop.confidence == Confidence.CONFIDENT
            assert hop.method != ResolutionMethod.NAME_HEURISTIC


def test_r1_config_path_hit_clean_mcp(r1_config_index: GraphIndex) -> None:
    request = PathRequest(
        repo=R1_REPO,
        entry=SymbolRef(qualified_name="app.api.routes.login.login_access_token"),
        toward=["config"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path(r1_config_index, request)

    assert result.paths
    path = result.paths[0]
    assert path.sink is not None
    assert path.sink.kind == SinkKind.CONFIG
    for hop in path.hops:
        assert hop.confidence == Confidence.CONFIDENT
        assert hop.method != ResolutionMethod.NAME_HEURISTIC


@pytest.fixture
def r4_spring_index() -> GraphIndex:
    sources = [(path, (R4_FIXTURE_ROOT / path).read_bytes()) for path in R4_FILES]
    return load_graph_index(R4_REPO, java_files=sources)


@pytest.fixture
def r5_express_index() -> GraphIndex:
    sources = [(path, (R5_FIXTURE_ROOT / path).read_bytes()) for path in R5_FILES]
    return load_graph_index(R5_REPO, typescript_files=sources)


@pytest.fixture
def r6_express_index() -> GraphIndex:
    sources = [(path, (R6_FIXTURE_ROOT / path).read_bytes()) for path in R6_FILES]
    return load_graph_index(R6_REPO, typescript_files=sources)


def test_r4_create_path_hit_clean(r4_spring_index: GraphIndex) -> None:
    request = PathRequest(
        repo=R4_REPO,
        entry=SymbolRef(
            qualified_name=(
                "io.github.raeperd.realworld.application.article."
                "ArticleRestController.postArticle"
            ),
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path(r4_spring_index, request)

    assert result.paths
    best_path = max(result.paths, key=lambda path: len(path.hops))
    assert len(best_path.hops) >= 2
    hop_targets = [hop.to.symbol for hop in best_path.hops]
    assert "createNewArticle" in (hop_targets[0] or "")
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.DB
    assert best_path.sink.location.symbol is not None
    assert "save" in best_path.sink.location.symbol

    for path in result.paths:
        for hop in path.hops:
            assert hop.confidence == Confidence.CONFIDENT
            assert hop.method != ResolutionMethod.NAME_HEURISTIC
            if hop.to.symbol is not None:
                assert "deleteArticleBySlug" not in hop.to.symbol
                assert "getArticleBySlug" not in hop.to.symbol

    interface_unresolved = [
        item
        for item in result.unresolved
        if "ArticleService" in (item.note or "") or "ArticleRepository" in (item.note or "")
    ]
    assert interface_unresolved == []


def test_r4_login_path_hit_clean(r4_spring_index: GraphIndex) -> None:
    request = PathRequest(
        repo=R4_REPO,
        entry=SymbolRef(
            qualified_name=(
                "io.github.raeperd.realworld.application.user.UserRestController.loginUser"
            ),
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path(r4_spring_index, request)

    assert result.paths
    best_path = max(result.paths, key=lambda path: len(path.hops))
    assert len(best_path.hops) >= 2
    hop_targets = [hop.to.symbol for hop in best_path.hops]
    assert "login" in (hop_targets[0] or "")
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.DB
    assert best_path.sink.location.symbol is not None
    assert "findFirstByEmail" in best_path.sink.location.symbol

    for path in result.paths:
        for hop in path.hops:
            assert hop.confidence == Confidence.CONFIDENT
            assert hop.method != ResolutionMethod.NAME_HEURISTIC
            if hop.to.symbol is not None:
                assert "signUp" not in hop.to.symbol

    interface_unresolved = [
        item
        for item in result.unresolved
        if "UserService" in (item.note or "") or "UserRepository" in (item.note or "")
    ]
    assert interface_unresolved == []


def test_r5_create_path_hit_clean(r5_express_index: GraphIndex) -> None:
    request = PathRequest(
        repo=R5_REPO,
        entry=SymbolRef(
            location=Location(
                file="src/app/routes/article/article.controller.ts",
                start_line=6,
                symbol="postArticleHandler",
            ),
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path(r5_express_index, request)

    assert result.paths
    best_path = max(result.paths, key=lambda path: len(path.hops))
    assert len(best_path.hops) >= 1
    assert "createArticle" in (best_path.hops[0].to.symbol or "")
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.DB

    for path in result.paths:
        for hop in path.hops:
            assert hop.confidence == Confidence.CONFIDENT
            assert hop.method != ResolutionMethod.NAME_HEURISTIC
            if hop.to.symbol is not None:
                assert "decoy" not in hop.to.symbol
                assert "deleteArticle" not in hop.to.symbol


def test_r6_create_path_hit_clean(r6_express_index: GraphIndex) -> None:
    request = PathRequest(
        repo=R6_REPO,
        entry=SymbolRef(
            location=Location(
                file="routes/api/articles.js",
                start_line=6,
                symbol="postArticleHandler",
            ),
        ),
        toward=["db"],
        include_hypotheses=False,
        max_hops=16,
        max_paths=5,
    )
    result = query_path(r6_express_index, request)

    assert result.paths
    best_path = result.paths[0]
    assert best_path.sink is not None
    assert best_path.sink.kind == SinkKind.DB

    for path in result.paths:
        for hop in path.hops:
            assert hop.confidence == Confidence.CONFIDENT
            assert hop.method != ResolutionMethod.NAME_HEURISTIC

