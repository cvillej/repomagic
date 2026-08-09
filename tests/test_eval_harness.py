"""Tests for eval harness loader, scorer, runner, and CLI."""

from __future__ import annotations

from pathlib import Path

import pytest

from repomagic.eval.cli import run as eval_run
from repomagic.eval.loader import (
    READY_CASE_IDS,
    EvalSuite,
    MisleadingRisk,
    PathRecovery,
    load_suite,
)
from repomagic.eval.report import SuiteReport
from repomagic.eval.runner import run_suite
from repomagic.eval.score import score_case
from repomagic.mcp.contract import PathItem, PathResult
from repomagic.stages import Confidence, ResolutionMethod
from repomagic.stages.ir import Location
from repomagic.stages.mcpmap import Edge


def test_load_suite_has_fourteen_ready_cases() -> None:
    suite = load_suite()
    assert isinstance(suite, EvalSuite)
    assert suite.suite_version == "0.3.0"
    assert {case.id for case in suite.cases} == set(READY_CASE_IDS)


def test_run_suite_all_hit() -> None:
    report = run_suite()
    assert isinstance(report, SuiteReport)
    assert report.hit_count == 14
    assert report.miss_count == 0
    assert report.misleading_count == 0
    assert not report.failed()


def test_run_suite_control_case_only() -> None:
    report = run_suite(case_id="ctrl-same-file-chain")
    assert len(report.cases) == 1
    assert report.cases[0].case_id == "ctrl-same-file-chain"
    assert report.cases[0].path_recovery == PathRecovery.HIT


def test_run_suite_r2_create_hit() -> None:
    report = run_suite(case_id="r2-http-create-task-db")
    assert report.cases[0].path_recovery == PathRecovery.HIT
    assert report.cases[0].misleading_risk == MisleadingRisk.CLEAN
    assert report.cases[0].hop_count >= 3


def test_score_miss_when_no_paths() -> None:
    suite = load_suite()
    case = next(c for c in suite.cases if c.id == "ctrl-same-file-chain")
    detail = score_case(case, PathResult(paths=[], unresolved=[]))
    assert detail.path_recovery == PathRecovery.MISS


def test_score_misleading_on_must_not() -> None:
    suite = load_suite()
    case = next(c for c in suite.cases if c.id == "r2-http-create-task-db")
    hop = Edge(
        from_=Location(file="a.go", start_line=1, symbol="CreateTask"),
        to=Location(file="internal/elasticsearch/task.go", start_line=2, symbol="Create"),
        confidence=Confidence.CONFIDENT,
        method=ResolutionMethod.IMPORT_RESOLVED,
    )
    path = PathItem(
        hops=[hop],
        sink=None,
    )
    detail = score_case(case, PathResult(paths=[path], unresolved=[]))
    assert detail.misleading_risk == MisleadingRisk.MISLEADING
    assert detail.path_recovery == PathRecovery.MISS


def test_cli_smoke(tmp_path: Path) -> None:
    out = tmp_path / "report.json"
    eval_run(
        suite=None,
        case=None,
        format="json",
        output=out,
        stop_on_control_miss=True,
    )
    assert out.exists()
    assert "hit" in out.read_text(encoding="utf-8")


def test_cli_exits_nonzero_on_unknown_case() -> None:
    with pytest.raises(ValueError, match="Unknown case id"):
        run_suite(case_id="not-a-case")


def test_stop_on_control_miss(monkeypatch: pytest.MonkeyPatch) -> None:
    suite = load_suite()

    def fake_run_case(case, repo_root: Path):
        from repomagic.eval.report import CaseScore

        if case.id == "ctrl-same-file-chain":
            return CaseScore(
                case_id=case.id,
                path_recovery=PathRecovery.MISS,
                misleading_risk=MisleadingRisk.CLEAN,
            )
        return CaseScore(
            case_id=case.id,
            path_recovery=PathRecovery.HIT,
            misleading_risk=MisleadingRisk.CLEAN,
        )

    monkeypatch.setattr("repomagic.eval.runner.run_case", fake_run_case)
    report = run_suite(suite, stop_on_control_miss=True)
    assert report.stopped_early
    assert report.stop_reason == "control case ctrl-same-file-chain missed"
    assert len(report.cases) == 1
