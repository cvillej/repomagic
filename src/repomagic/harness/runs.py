"""Harness run directory helpers."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from repomagic.config import find_repo_root
from repomagic.harness.classify import classify_stop
from repomagic.harness.models import (
    EvaluationArtifact,
    ExplorationArtifact,
    QueryArtifact,
    RunMeta,
    SupervisorArtifact,
)

ARTIFACT_NAMES = (
    "meta.json",
    "exploration.json",
    "query.json",
    "evaluation.json",
    "supervisor.json",
)


def default_runs_root(repo_root: Path | None = None) -> Path:
    root = repo_root or find_repo_root()
    return root / "eval" / "harness" / "runs"


def create_run_dir(case_id: str, *, repo_root: Path | None = None) -> Path:
    run_id = datetime.now(tz=UTC).strftime("%Y%m%dT%H%M%S") + "-" + uuid4().hex[:8]
    run_dir = default_runs_root(repo_root) / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    meta = RunMeta(run_id=run_id, case_id=case_id)
    (run_dir / "meta.json").write_text(
        meta.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    return run_dir


def _load_json(path: Path, model: type):
    return model.model_validate_json(path.read_text(encoding="utf-8"))


def load_run_artifacts(run_dir: Path) -> tuple[
    RunMeta,
    ExplorationArtifact,
    QueryArtifact,
    EvaluationArtifact,
    SupervisorArtifact | None,
]:
    meta = _load_json(run_dir / "meta.json", RunMeta)
    exploration = _load_json(run_dir / "exploration.json", ExplorationArtifact)
    query = _load_json(run_dir / "query.json", QueryArtifact)
    evaluation = _load_json(run_dir / "evaluation.json", EvaluationArtifact)
    supervisor_path = run_dir / "supervisor.json"
    supervisor = None
    if supervisor_path.exists():
        supervisor = _load_json(supervisor_path, SupervisorArtifact)
    return meta, exploration, query, evaluation, supervisor


class ValidationError(Exception):
    """Harness run validation failed."""


def validate_run_dir(run_dir: Path) -> SupervisorArtifact:
    if not run_dir.is_dir():
        msg = f"Not a directory: {run_dir}"
        raise ValidationError(msg)

    missing = [name for name in ARTIFACT_NAMES if not (run_dir / name).exists()]
    if missing:
        msg = f"Missing artifacts: {missing}"
        raise ValidationError(msg)

    meta, exploration, query, evaluation, supervisor = load_run_artifacts(run_dir)

    if exploration.case_id != meta.case_id:
        msg = "exploration.case_id does not match meta.case_id"
        raise ValidationError(msg)
    if query.case_id != meta.case_id:
        msg = "query.case_id does not match meta.case_id"
        raise ValidationError(msg)
    if evaluation.case_id != meta.case_id:
        msg = "evaluation.case_id does not match meta.case_id"
        raise ValidationError(msg)

    expected = classify_stop(exploration, evaluation)
    if supervisor is None:
        msg = "supervisor.json missing"
        raise ValidationError(msg)
    if supervisor.stop_code != expected.stop_code:
        msg = (
            f"supervisor stop_code {supervisor.stop_code!r} "
            f"!= expected {expected.stop_code!r}"
        )
        raise ValidationError(msg)

    hitl_path = run_dir / "hitl_ticket.json"
    if supervisor.stop_code.value in ("zoekt", "inventory", "label"):
        if not hitl_path.exists():
            msg = f"HITL ticket required for stop_code {supervisor.stop_code}"
            raise ValidationError(msg)
    elif hitl_path.exists():
        msg = "hitl_ticket.json present but stop_code does not require HITL"
        raise ValidationError(msg)

    return supervisor


def run_status(run_dir: Path) -> dict[str, object]:
    supervisor = validate_run_dir(run_dir)
    payload = {
        "run_dir": str(run_dir),
        "case_id": supervisor.case_id,
        "stop_code": supervisor.stop_code.value,
        "rationale": supervisor.rationale,
        "next_role": supervisor.next_role,
        "valid": True,
    }
    return payload


def write_supervisor_from_classify(run_dir: Path) -> SupervisorArtifact:
    _, exploration, _, evaluation, _ = load_run_artifacts(run_dir)
    supervisor = classify_stop(exploration, evaluation)
    (run_dir / "supervisor.json").write_text(
        supervisor.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    return supervisor
