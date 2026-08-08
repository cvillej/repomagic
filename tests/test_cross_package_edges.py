"""Cross-package import-aware resolution (P3 scope 19)."""

from __future__ import annotations

from pathlib import Path

import pytest

from repomagic.stages import (
    Confidence,
    ResolutionMethod,
    UnresolvedReason,
    run_go_pipeline,
)

FIXTURE_ROOT = Path("eval/fixtures/cross-package-chain")
REPO_KEY = "eval/fixtures/cross-package-chain"

CHAIN_FILES = [
    "internal/handler/handler.go",
    "internal/svc/service.go",
    "internal/repo/repo.go",
    "internal/db/queries.go",
]


@pytest.fixture
def cross_package_sources() -> list[tuple[str, bytes]]:
    return [(path, (FIXTURE_ROOT / path).read_bytes()) for path in CHAIN_FILES]


def test_cross_package_import_resolved_chain(cross_package_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, result = run_go_pipeline(REPO_KEY, cross_package_sources)

    assert len(result.unresolved) == 0
    assert len(result.edges) == 3

    edge_pairs = {(edge.from_symbol_id, edge.to_symbol_id) for edge in result.edges}
    assert ("sym:handler.Handler.Create", "sym:svc.Service.Create") in edge_pairs
    assert ("sym:svc.Service.Create", "sym:repo.Repository.Insert") in edge_pairs
    assert ("sym:repo.Repository.Insert", "sym:db.Queries.InsertTask") in edge_pairs

    for edge in result.edges:
        assert edge.confidence == Confidence.CONFIDENT
        assert edge.method == ResolutionMethod.IMPORT_RESOLVED
        assert edge.evidence.import_id is not None
        assert edge.evidence.import_id.startswith("imp:")

    import_ids = {imp.id for imp in bundle.imports}
    for edge in result.edges:
        assert edge.evidence.import_id in import_ids


def test_cross_package_does_not_break_same_file_control() -> None:
    control_file = "eval/fixtures/same-file-chain/chain.go"
    control_source = Path(control_file).read_bytes()
    _, _, result = run_go_pipeline(
        "eval/fixtures/same-file-chain",
        [(control_file, control_source)],
    )

    assert len(result.unresolved) == 0
    assert len(result.edges) == 2
    assert all(edge.method == ResolutionMethod.SAME_FILE_AST for edge in result.edges)
