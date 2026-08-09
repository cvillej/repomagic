"""Express / Prisma / Mongoose entry and sink label tests (P19)."""

from __future__ import annotations

from pathlib import Path

from repomagic.stages.ir import EntryKind, SinkKind
from repomagic.stages.typescript.pipeline import run_typescript_pipeline

R5_ROOT = Path("eval/fixtures/r5-express-slice")
R5_FILES = [
    "src/app/routes/article/article.controller.ts",
    "src/app/routes/article/article.service.ts",
    "src/prisma/prisma-client.ts",
]

R6_ROOT = Path("eval/fixtures/r6-express-slice")
R6_FILES = [
    "routes/api/articles.js",
    "routes/auth.js",
    "models/Article.js",
]


def test_express_router_entry_labels() -> None:
    sources = [(path, (R5_ROOT / path).read_bytes()) for path in R5_FILES]
    _, bundle, _ = run_typescript_pipeline("eval/fixtures/r5-express-slice", sources)
    entries = bundle.entry_candidates
    assert any(
        entry.kind == EntryKind.HTTP_HANDLER and entry.heuristic == "express_router_method"
        for entry in entries
    )
    post_entries = [
        entry
        for entry in entries
        if entry.route_hint == "/articles" or entry.route_hint == "/"
    ]
    assert post_entries


def test_prisma_sink_labels() -> None:
    sources = [(path, (R5_ROOT / path).read_bytes()) for path in R5_FILES]
    _, bundle, _ = run_typescript_pipeline("eval/fixtures/r5-express-slice", sources)
    sinks = bundle.sink_candidates
    assert any(sink.kind == SinkKind.DB and sink.heuristic == "prisma_client_method" for sink in sinks)
    assert any(sink.operation_hint == "CREATE" for sink in sinks)


def test_mongoose_sink_labels() -> None:
    sources = [(path, (R6_ROOT / path).read_bytes()) for path in R6_FILES]
    _, bundle, _ = run_typescript_pipeline("eval/fixtures/r6-express-slice", sources)
    sinks = bundle.sink_candidates
    assert any(
        sink.kind == SinkKind.DB and sink.heuristic == "mongoose_model_method" for sink in sinks
    )
    assert any(sink.operation_hint == "SAVE" for sink in sinks)
