"""End-to-end same-file control fixture (P3 scope 18)."""

from __future__ import annotations

from pathlib import Path

import pytest

from repomagic.stages import (
    Confidence,
    ResolutionMethod,
    run_same_file_pipeline,
    to_mcp_edge,
)

CONTROL_FILE = "eval/fixtures/same-file-chain/chain.go"
REPO_KEY = "eval/fixtures/same-file-chain"


@pytest.fixture
def control_source() -> bytes:
    return Path(CONTROL_FILE).read_bytes()


def test_same_file_control_pipeline_hit_clean(control_source: bytes) -> None:
    _, bundle, result = run_same_file_pipeline(
        REPO_KEY,
        [(CONTROL_FILE, control_source)],
    )

    symbol_ids = {symbol.name: symbol.id for symbol in bundle.symbols}
    assert symbol_ids["Entry"] == "sym:samefilechain.Entry"
    assert symbol_ids["Mid"] == "sym:samefilechain.Mid"
    assert symbol_ids["SinkDB"] == "sym:samefilechain.SinkDB"

    assert len(result.unresolved) == 0
    assert len(result.edges) == 2

    edge_pairs = [(edge.from_symbol_id, edge.to_symbol_id) for edge in result.edges]
    assert ("sym:samefilechain.Entry", "sym:samefilechain.Mid") in edge_pairs
    assert ("sym:samefilechain.Mid", "sym:samefilechain.SinkDB") in edge_pairs

    for edge in result.edges:
        assert edge.confidence == Confidence.CONFIDENT
        assert edge.method == ResolutionMethod.SAME_FILE_AST
        assert edge.evidence.note is not None


def test_same_file_control_mcp_hops(control_source: bytes) -> None:
    _, bundle, result = run_same_file_pipeline(
        REPO_KEY,
        [(CONTROL_FILE, control_source)],
    )

    symbols_by_id = {symbol.id: symbol for symbol in bundle.symbols}
    call_sites_by_id = {call_site.id: call_site for call_site in bundle.call_sites}

    mcp_edges = [
        to_mcp_edge(edge, symbols_by_id, call_sites_by_id=call_sites_by_id)
        for edge in result.edges
    ]

    assert len(mcp_edges) == 2

    entry_to_mid = next(edge for edge in mcp_edges if edge.from_.symbol == "Entry")
    assert entry_to_mid.to.symbol == "Mid"
    assert entry_to_mid.call_site is not None
    assert entry_to_mid.call_site.start_line == 7

    mid_to_sink = next(edge for edge in mcp_edges if edge.from_.symbol == "Mid")
    assert mid_to_sink.to.symbol == "SinkDB"
    assert mid_to_sink.call_site is not None
    assert mid_to_sink.call_site.start_line == 12


def test_same_file_control_entry_sink_candidates(control_source: bytes) -> None:
    _, bundle, _ = run_same_file_pipeline(
        REPO_KEY,
        [(CONTROL_FILE, control_source)],
    )

    assert len(bundle.entry_candidates) == 1
    assert bundle.entry_candidates[0].symbol_id == "sym:samefilechain.Entry"
    assert bundle.entry_candidates[0].heuristic == "function_entry_by_name"

    assert len(bundle.sink_candidates) == 1
    assert bundle.sink_candidates[0].symbol_id == "sym:samefilechain.SinkDB"
    assert bundle.sink_candidates[0].heuristic == "db_sink_by_name"
