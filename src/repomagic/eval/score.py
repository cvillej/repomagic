"""Score PathResult against eval case expectations."""

from __future__ import annotations

from dataclasses import dataclass, field

from repomagic.eval.loader import EvalCase, MisleadingRisk, PathRecovery
from repomagic.mcp.contract import PathItem, PathResult
from repomagic.stages import Confidence, ResolutionMethod
from repomagic.stages.ir import SinkKind


@dataclass(frozen=True)
class ScoreDetail:
    path_recovery: PathRecovery
    misleading_risk: MisleadingRisk
    reasons: list[str] = field(default_factory=list)
    matched_symbols: list[str] = field(default_factory=list)
    missing_symbols: list[str] = field(default_factory=list)
    must_not_hits: list[str] = field(default_factory=list)


def _path_tokens(path: PathItem) -> set[str]:
    tokens: set[str] = set()
    for hop in path.hops:
        if hop.from_.symbol:
            tokens.add(hop.from_.symbol)
        if hop.to.symbol:
            tokens.add(hop.to.symbol)
        if hop.from_.file:
            tokens.add(hop.from_.file)
        if hop.to.file:
            tokens.add(hop.to.file)
    if path.sink is not None:
        if path.sink.location.symbol:
            tokens.add(path.sink.location.symbol)
        if path.sink.location.file:
            tokens.add(path.sink.location.file)
    return tokens


def _path_text(path: PathItem) -> str:
    parts: list[str] = []
    for hop in path.hops:
        if hop.to.symbol:
            parts.append(hop.to.symbol)
        if hop.to.file:
            parts.append(hop.to.file)
    if path.sink is not None and path.sink.location.symbol:
        parts.append(path.sink.location.symbol)
    return " ".join(parts).lower()


def _confident_clean(path: PathItem) -> bool:
    for hop in path.hops:
        if hop.confidence != Confidence.CONFIDENT:
            return False
        if hop.method == ResolutionMethod.NAME_HEURISTIC:
            return False
    return True


def _check_must_not(path: PathItem, banned: list[str]) -> list[str]:
    if not banned:
        return []
    text = _path_text(path)
    hits = [token for token in banned if token.lower() in text]
    return hits


def _symbol_present(tokens: set[str], text: str, symbol: str) -> bool:
    if symbol in tokens:
        return True
    return symbol.lower() in text


def score_case(case: EvalCase, result: PathResult) -> ScoreDetail:
    reasons: list[str] = []
    if not result.paths:
        return ScoreDetail(
            path_recovery=PathRecovery.MISS,
            misleading_risk=MisleadingRisk.CLEAN,
            reasons=["no paths returned"],
        )

    best = max(result.paths, key=lambda path: len(path.hops))
    if not _confident_clean(best):
        reasons.append("best path has non-confident or name_heuristic hops")

    must_not_hits = _check_must_not(best, case.must_not_substrings)
    misleading = MisleadingRisk.MISLEADING if must_not_hits else MisleadingRisk.CLEAN

    tokens = _path_tokens(best)
    text = _path_text(best)
    expect = case.expect

    matched: list[str] = []
    missing: list[str] = []
    for symbol in expect.symbols:
        if _symbol_present(tokens, text, symbol):
            matched.append(symbol)
        else:
            missing.append(symbol)

    for substring in expect.substrings:
        if substring.lower() in text:
            matched.append(substring)
        else:
            missing.append(substring)

    checks_ok = True
    if expect.min_hops is not None and len(best.hops) < expect.min_hops:
        checks_ok = False
        reasons.append(f"expected at least {expect.min_hops} hops, got {len(best.hops)}")

    if expect.sink_symbol_contains:
        sink_symbol = best.sink.location.symbol if best.sink else None
        if not sink_symbol or expect.sink_symbol_contains not in sink_symbol:
            checks_ok = False
            reasons.append(f"sink missing {expect.sink_symbol_contains!r}")

    if expect.require_db_sink and (best.sink is None or best.sink.kind != SinkKind.DB):
        checks_ok = False
        reasons.append("expected db sink")

    if expect.require_config_sink and (
        best.sink is None or best.sink.kind != SinkKind.CONFIG
    ):
        checks_ok = False
        reasons.append("expected config sink")

    required_count = len(expect.symbols) + len(expect.substrings)
    matched_count = len(matched)

    if misleading == MisleadingRisk.MISLEADING:
        return ScoreDetail(
            path_recovery=PathRecovery.MISS,
            misleading_risk=misleading,
            reasons=[*reasons, f"must_not hit: {must_not_hits}"],
            matched_symbols=matched,
            missing_symbols=missing,
            must_not_hits=must_not_hits,
        )

    if (required_count == 0 or matched_count == required_count) and checks_ok:
        recovery = PathRecovery.HIT
    elif case.partial_ok and matched_count > 0 and checks_ok:
        recovery = PathRecovery.PARTIAL
        reasons.append("partial_ok: some expected present")
    elif case.partial_ok and matched_count > 0:
        recovery = PathRecovery.PARTIAL
        reasons.append("partial_ok with structural gaps")
    else:
        recovery = PathRecovery.MISS
        if missing:
            reasons.append(f"missing expected: {missing}")

    return ScoreDetail(
        path_recovery=recovery,
        misleading_risk=misleading,
        reasons=reasons,
        matched_symbols=matched,
        missing_symbols=missing,
        must_not_hits=must_not_hits,
    )
