"""Run eval suite cases and produce reports."""

from __future__ import annotations

from pathlib import Path

from repomagic.config import find_repo_root
from repomagic.eval.index import build_index
from repomagic.eval.loader import EvalCase, EvalSuite, PathRecovery, load_suite
from repomagic.eval.report import CaseScore, SuiteReport
from repomagic.eval.score import score_case
from repomagic.mcp.contract import PathRequest
from repomagic.query import query_path


def run_case(case: EvalCase, repo_root: Path) -> CaseScore:
    index = build_index(case, repo_root)
    request = PathRequest(
        repo=case.fixture.repo_key,
        entry=case.path.entry,
        toward=case.path.toward,
        include_hypotheses=case.path.include_hypotheses,
        max_hops=case.path.max_hops,
        max_paths=case.path.max_paths,
    )
    result = query_path(index, request)
    detail = score_case(case, result)
    best_hops = 0
    if result.paths:
        best_hops = len(max(result.paths, key=lambda path: len(path.hops)).hops)
    return CaseScore(
        case_id=case.id,
        path_recovery=detail.path_recovery,
        misleading_risk=detail.misleading_risk,
        reasons=detail.reasons,
        hop_count=best_hops,
        path_count=len(result.paths),
    )


def run_suite(
    suite: EvalSuite | None = None,
    *,
    suite_path: Path | None = None,
    repo_root: Path | None = None,
    case_id: str | None = None,
    stop_on_control_miss: bool = True,
) -> SuiteReport:
    loaded = suite or load_suite(suite_path)
    root = repo_root or find_repo_root()
    cases = loaded.cases
    if case_id is not None:
        cases = [case for case in cases if case.id == case_id]
        if not cases:
            msg = f"Unknown case id: {case_id}"
            raise ValueError(msg)

    scores: list[CaseScore] = []
    stopped_early = False
    stop_reason: str | None = None

    for case in cases:
        score = run_case(case, root)
        scores.append(score)
        if (
            stop_on_control_miss
            and case.stop_on_miss
            and score.path_recovery == PathRecovery.MISS
        ):
            stopped_early = True
            stop_reason = f"control case {case.id} missed"
            break

    return SuiteReport(
        suite_version=loaded.suite_version,
        cases=scores,
        stopped_early=stopped_early,
        stop_reason=stop_reason,
    )
