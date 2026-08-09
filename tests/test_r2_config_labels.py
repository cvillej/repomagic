"""R2 config path labels — envvar Get and pgx pool open (P10)."""

from __future__ import annotations

from pathlib import Path

import pytest

from repomagic.stages import Confidence, run_go_pipeline
from repomagic.stages.ir import SinkKind

FIXTURE_ROOT = Path("eval/fixtures/r2-slice")
REPO_KEY = "eval/fixtures/r2-slice"

R2_CONFIG_FILES = [
    "internal/envvar/envvar.go",
    "cmd/internal/postgresql.go",
    "cmd/rest-server/main.go",
]


@pytest.fixture
def r2_config_sources() -> list[tuple[str, bytes]]:
    return [(path, (FIXTURE_ROOT / path).read_bytes()) for path in R2_CONFIG_FILES]


def test_r2_env_config_get_sink(r2_config_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_go_pipeline(REPO_KEY, r2_config_sources)

    config_sinks = [
        sink
        for sink in bundle.sink_candidates
        if sink.heuristic == "env_config_get"
        and sink.kind == SinkKind.CONFIG
        and sink.discovery_confidence == Confidence.CONFIDENT
    ]
    assert config_sinks
    assert any("NewPostgreSQL" in (sink.location.symbol or "") for sink in config_sinks)


def test_r2_pgx_pool_open_sink(r2_config_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_go_pipeline(REPO_KEY, r2_config_sources)

    db_sinks = [
        sink
        for sink in bundle.sink_candidates
        if sink.heuristic == "pgx_pool_open"
        and sink.kind == SinkKind.DB
        and sink.discovery_confidence == Confidence.CONFIDENT
    ]
    operations = {sink.operation_hint for sink in db_sinks}
    assert "NEW" in operations
    assert "PING" in operations


def test_r2_os_getenv_sink(r2_config_sources: list[tuple[str, bytes]]) -> None:
    _, bundle, _ = run_go_pipeline(REPO_KEY, r2_config_sources)

    getenv_sinks = [
        sink
        for sink in bundle.sink_candidates
        if sink.heuristic == "os_getenv"
        and sink.kind == SinkKind.CONFIG
    ]
    assert getenv_sinks
