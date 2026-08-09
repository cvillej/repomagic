"""Spring entry/sink label heuristics for Java (P18 scope 954)."""

from __future__ import annotations

import pytest

from repomagic.stages import Confidence, run_java_pipeline
from repomagic.stages.ir import EntryKind, SinkKind

REPO_KEY = "spring-label-fixture"

CONTROLLER_SOURCE = b"""\
package com.example;

@RestController
class ArticleRestController {
    @PostMapping("/articles")
    public void postArticle() {
        helper();
    }

    public void notAnEntry() {}
}
"""

REPOSITORY_SOURCE = b"""\
package com.example;

interface ArticleRepository extends Repository<Article, Long> {
    Article save(Article article);
    void deleteArticleByAuthorAndContentsTitleSlug(User author, String slug);
}

interface PlainRepository {
    void findAll();
}
"""

PLAIN_CLASS_SOURCE = b"""\
package com.example;

class PlainController {
    public void handler() {}
}
"""


@pytest.fixture
def spring_sources() -> list[tuple[str, bytes]]:
    return [
        ("com/example/ArticleRestController.java", CONTROLLER_SOURCE),
        ("com/example/ArticleRepository.java", REPOSITORY_SOURCE),
        ("com/example/PlainController.java", PLAIN_CLASS_SOURCE),
    ]


def test_spring_post_mapping_entry(spring_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_java_pipeline(REPO_KEY, spring_sources)

    post_entries = [
        entry
        for entry in bundle.entry_candidates
        if entry.symbol_id == "sym:com.example.ArticleRestController.postArticle"
    ]
    assert len(post_entries) == 1
    entry = post_entries[0]
    assert entry.kind == EntryKind.HTTP_HANDLER
    assert entry.heuristic == "spring_request_mapping"
    assert entry.discovery_confidence == Confidence.CONFIDENT
    assert entry.route_hint == "/articles"


def test_plain_method_is_not_spring_entry(spring_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_java_pipeline(REPO_KEY, spring_sources)

    non_entries = [
        entry
        for entry in bundle.entry_candidates
        if entry.symbol_id
        in {
            "sym:com.example.ArticleRestController.notAnEntry",
            "sym:com.example.PlainController.handler",
        }
    ]
    assert non_entries == []


def test_spring_data_repository_sinks(spring_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_java_pipeline(REPO_KEY, spring_sources)

    save_sinks = [
        sink
        for sink in bundle.sink_candidates
        if sink.symbol_id == "sym:com.example.ArticleRepository.save"
    ]
    assert len(save_sinks) == 1
    assert save_sinks[0].kind == SinkKind.DB
    assert save_sinks[0].heuristic == "spring_data_repository_method"
    assert save_sinks[0].operation_hint == "SAVE"
    assert save_sinks[0].discovery_confidence == Confidence.CONFIDENT

    delete_sinks = [
        sink
        for sink in bundle.sink_candidates
        if sink.symbol_id
        == "sym:com.example.ArticleRepository.deleteArticleByAuthorAndContentsTitleSlug"
    ]
    assert len(delete_sinks) == 1
    assert delete_sinks[0].operation_hint == "DELETE"


def test_plain_interface_is_not_db_sink(spring_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_java_pipeline(REPO_KEY, spring_sources)

    plain_sinks = [
        sink
        for sink in bundle.sink_candidates
        if sink.symbol_id == "sym:com.example.PlainRepository.findAll"
    ]
    assert plain_sinks == []


def test_interface_methods_are_extracted(spring_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_java_pipeline(REPO_KEY, spring_sources)

    method_names = {symbol.qualified_name for symbol in bundle.symbols}
    assert "com.example.ArticleRepository.save" in method_names
    assert "com.example.PlainRepository.findAll" in method_names
