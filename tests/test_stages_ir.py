"""Tests for stage IR contracts and MCP mapping (P3 scope 23)."""

from __future__ import annotations

import pytest

from repomagic.stages import (
    Confidence,
    ExtractBundle,
    PackageRef,
    ResolutionMethod,
    ResolvedEdge,
    ResolveResult,
    Symbol,
    to_mcp_edge,
)
from repomagic.stages.stubs import StubExtractor, StubParser, StubResolver
from repomagic.stages.ir import (
    CallSite,
    EdgeEvidence,
    EntryCandidate,
    EntryKind,
    Location,
    SinkCandidate,
    SinkKind,
    SymbolKind,
)

CONTROL_FILE = "eval/fixtures/same-file-chain/chain.go"
REPO_KEY = "eval/fixtures/same-file-chain"


def _control_location(symbol: str, start_line: int, end_line: int | None = None) -> Location:
    return Location(
        file=CONTROL_FILE,
        start_line=start_line,
        end_line=end_line,
        symbol=symbol,
    )


def control_extract_bundle() -> ExtractBundle:
    """Hand-built control fixture IR from docs/STAGE_IR.md § Worked example 1."""
    return ExtractBundle(
        repo_key=REPO_KEY,
        packages=[
            PackageRef(
                id="pkg:samefilechain",
                name="samefilechain",
                module_path="github.com/repomagic/eval/fixtures/same-file-chain",
                file=CONTROL_FILE,
            ),
        ],
        symbols=[
            Symbol(
                id="sym:samefilechain.Entry",
                kind=SymbolKind.FUNC,
                name="Entry",
                qualified_name="samefilechain.Entry",
                package_id="pkg:samefilechain",
                location=_control_location("Entry", 6, 8),
            ),
            Symbol(
                id="sym:samefilechain.Mid",
                kind=SymbolKind.FUNC,
                name="Mid",
                qualified_name="samefilechain.Mid",
                package_id="pkg:samefilechain",
                location=_control_location("Mid", 11, 13),
            ),
            Symbol(
                id="sym:samefilechain.SinkDB",
                kind=SymbolKind.FUNC,
                name="SinkDB",
                qualified_name="samefilechain.SinkDB",
                package_id="pkg:samefilechain",
                location=_control_location("SinkDB", 16, 16),
            ),
        ],
        imports=[],
        call_sites=[
            CallSite(
                id="cs:eval/fixtures/same-file-chain/chain.go:7",
                file=CONTROL_FILE,
                location=_control_location("", 7, 7),
                enclosing_symbol_id="sym:samefilechain.Entry",
                callee_name="Mid",
                argument_count=0,
                unresolved_placeholder=True,
            ),
            CallSite(
                id="cs:eval/fixtures/same-file-chain/chain.go:12",
                file=CONTROL_FILE,
                location=_control_location("", 12, 12),
                enclosing_symbol_id="sym:samefilechain.Mid",
                callee_name="SinkDB",
                argument_count=0,
                unresolved_placeholder=True,
            ),
        ],
        entry_candidates=[
            EntryCandidate(
                symbol_id="sym:samefilechain.Entry",
                kind=EntryKind.FUNCTION,
                location=_control_location("Entry", 6),
                heuristic="function_entry_by_name",
                discovery_confidence=Confidence.HYPOTHESIS,
            ),
        ],
        sink_candidates=[
            SinkCandidate(
                symbol_id="sym:samefilechain.SinkDB",
                kind=SinkKind.DB,
                location=_control_location("SinkDB", 16),
                heuristic="db_sink_by_name",
                discovery_confidence=Confidence.HYPOTHESIS,
            ),
        ],
    )


def control_resolve_result() -> ResolveResult:
    """Hand-built control resolve output from docs/STAGE_IR.md § Worked example 1."""
    return ResolveResult(
        edges=[
            ResolvedEdge(
                from_symbol_id="sym:samefilechain.Entry",
                to_symbol_id="sym:samefilechain.Mid",
                call_site_id="cs:eval/fixtures/same-file-chain/chain.go:7",
                confidence=Confidence.CONFIDENT,
                method=ResolutionMethod.SAME_FILE_AST,
                evidence=EdgeEvidence(
                    call_site_id="cs:eval/fixtures/same-file-chain/chain.go:7",
                    import_id=None,
                    note="Same-file identifier Mid",
                ),
            ),
            ResolvedEdge(
                from_symbol_id="sym:samefilechain.Mid",
                to_symbol_id="sym:samefilechain.SinkDB",
                call_site_id="cs:eval/fixtures/same-file-chain/chain.go:12",
                confidence=Confidence.CONFIDENT,
                method=ResolutionMethod.SAME_FILE_AST,
                evidence=EdgeEvidence(
                    call_site_id="cs:eval/fixtures/same-file-chain/chain.go:12",
                    import_id=None,
                    note="Same-file identifier SinkDB",
                ),
            ),
        ],
        unresolved=[],
    )


def test_control_extract_bundle_round_trip() -> None:
    bundle = control_extract_bundle()
    restored = ExtractBundle.model_validate_json(bundle.model_dump_json())
    assert restored.repo_key == REPO_KEY
    assert len(restored.symbols) == 3
    assert len(restored.call_sites) == 2
    assert restored.entry_candidates[0].symbol_id == "sym:samefilechain.Entry"
    assert restored.sink_candidates[0].kind == SinkKind.DB


def test_resolve_edges_carry_confidence_method_evidence() -> None:
    result = control_resolve_result()
    assert len(result.edges) == 2
    for edge in result.edges:
        assert edge.confidence == Confidence.CONFIDENT
        assert edge.method == ResolutionMethod.SAME_FILE_AST
        assert edge.evidence.call_site_id == edge.call_site_id
        assert edge.evidence.note is not None


def test_mcp_map_control_chain() -> None:
    bundle = control_extract_bundle()
    result = control_resolve_result()
    symbols_by_id = {symbol.id: symbol for symbol in bundle.symbols}
    call_sites_by_id = {cs.id: cs for cs in bundle.call_sites}

    mcp_edges = [
        to_mcp_edge(edge, symbols_by_id, call_sites_by_id=call_sites_by_id)
        for edge in result.edges
    ]

    assert len(mcp_edges) == 2

    entry_to_mid = mcp_edges[0]
    assert entry_to_mid.from_.symbol == "Entry"
    assert entry_to_mid.to.symbol == "Mid"
    assert entry_to_mid.confidence == Confidence.CONFIDENT
    assert entry_to_mid.method == ResolutionMethod.SAME_FILE_AST
    assert entry_to_mid.call_site is not None
    assert entry_to_mid.call_site.start_line == 7

    mid_to_sink = mcp_edges[1]
    assert mid_to_sink.from_.symbol == "Mid"
    assert mid_to_sink.to.symbol == "SinkDB"
    assert mid_to_sink.confidence == Confidence.CONFIDENT
    assert mid_to_sink.method == ResolutionMethod.SAME_FILE_AST
    assert mid_to_sink.call_site is not None
    assert mid_to_sink.call_site.start_line == 12


def test_mcp_edge_serializes_from_alias() -> None:
    bundle = control_extract_bundle()
    result = control_resolve_result()
    symbols_by_id = {symbol.id: symbol for symbol in bundle.symbols}
    edge = to_mcp_edge(result.edges[0], symbols_by_id)
    payload = edge.model_dump(mode="json", by_alias=True)
    assert "from" in payload
    assert payload["from"]["symbol"] == "Entry"
    assert "from_" not in payload


def test_stubs_not_public_exports() -> None:
    import repomagic.stages as stages

    for name in ("StubParser", "StubExtractor", "StubResolver"):
        assert name not in stages.__all__


@pytest.mark.parametrize(
    ("stub", "method_name", "args"),
    [
        (StubParser(), "parse", ("chain.go", b"package main")),
        (StubExtractor(), "extract", ([],)),
        (StubResolver(), "resolve", (control_extract_bundle(),)),
    ],
)
def test_stubs_fail_closed(stub, method_name: str, args: tuple) -> None:
    with pytest.raises(NotImplementedError, match="not implemented"):
        getattr(stub, method_name)(*args)


def test_to_mcp_edge_missing_symbol_raises() -> None:
    result = control_resolve_result()
    with pytest.raises(KeyError, match="Missing symbol"):
        to_mcp_edge(result.edges[0], symbols_by_id={})
