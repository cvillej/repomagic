"""Tests for dev harness loop artifacts and stop classification."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from repomagic.harness.classify import classify_stop
from repomagic.harness.models import (
    Blocker,
    BlockerKind,
    EvaluationArtifact,
    ExplorationArtifact,
    StopCode,
)
from repomagic.harness.runs import ValidationError, validate_run_dir

EXAMPLE_RUN = Path("eval/harness/examples/control-hit")


def test_validate_control_hit_example() -> None:
    supervisor = validate_run_dir(EXAMPLE_RUN)
    assert supervisor.stop_code == StopCode.OK


def test_classify_ok_on_hit_clean() -> None:
    exploration = ExplorationArtifact(
        case_id="ctrl-same-file-chain",
        repo="eval/fixtures/same-file-chain",
    )
    evaluation = EvaluationArtifact(
        case_id="ctrl-same-file-chain",
        path_recovery="hit",
        misleading_risk="clean",
    )
    result = classify_stop(exploration, evaluation)
    assert result.stop_code == StopCode.OK


def test_classify_zoekt_blocker_beats_graph_miss() -> None:
    exploration = ExplorationArtifact(
        case_id="r2-http-create-task-db",
        repo="eval/fixtures/r2-slice",
        blockers=[
            Blocker(
                kind=BlockerKind.ZOEKT,
                symptom="search empty for CreateTask",
                tool="search",
                repro="ingest + search handler",
            ),
        ],
    )
    evaluation = EvaluationArtifact(
        case_id="r2-http-create-task-db",
        path_recovery="miss",
        misleading_risk="clean",
    )
    result = classify_stop(exploration, evaluation)
    assert result.stop_code == StopCode.ZOEKT
    assert result.hitl_ticket_ref == "hitl_ticket.json"


def test_classify_inventory_blocker() -> None:
    exploration = ExplorationArtifact(
        case_id="r1-http-login-db",
        repo="eval/fixtures/r1-fastapi-slice",
        blockers=[
            Blocker(
                kind=BlockerKind.INVENTORY,
                symptom="repo_info 404",
                tool="repo_info",
                repro="ingest missing",
            ),
        ],
    )
    evaluation = EvaluationArtifact(
        case_id="r1-http-login-db",
        path_recovery="miss",
        misleading_risk="clean",
    )
    result = classify_stop(exploration, evaluation)
    assert result.stop_code == StopCode.INVENTORY


def test_classify_graph_on_miss_no_blockers() -> None:
    exploration = ExplorationArtifact(
        case_id="r2-http-create-task-db",
        repo="eval/fixtures/r2-slice",
    )
    evaluation = EvaluationArtifact(
        case_id="r2-http-create-task-db",
        path_recovery="miss",
        misleading_risk="clean",
    )
    result = classify_stop(exploration, evaluation)
    assert result.stop_code == StopCode.GRAPH
    assert result.next_role == "querier"


def test_validate_requires_hitl_ticket_for_zoekt(tmp_path: Path) -> None:
    run_dir = tmp_path / "run"
    shutil.copytree(EXAMPLE_RUN, run_dir)
    exploration = ExplorationArtifact.model_validate_json(
        (run_dir / "exploration.json").read_text(encoding="utf-8")
    )
    exploration.blockers.append(
        Blocker(
            kind=BlockerKind.ZOEKT,
            symptom="search failed",
            tool="search",
            repro="x",
        ),
    )
    (run_dir / "exploration.json").write_text(
        exploration.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    evaluation = EvaluationArtifact(
        case_id="ctrl-same-file-chain",
        path_recovery="miss",
        misleading_risk="clean",
    )
    (run_dir / "evaluation.json").write_text(
        evaluation.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    supervisor = classify_stop(exploration, evaluation)
    (run_dir / "supervisor.json").write_text(
        supervisor.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="HITL ticket required"):
        validate_run_dir(run_dir)
