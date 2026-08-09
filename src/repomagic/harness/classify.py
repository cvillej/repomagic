"""Supervisor stop classification from harness artifacts."""

from __future__ import annotations

from repomagic.harness.models import (
    BlockerKind,
    EvaluationArtifact,
    ExplorationArtifact,
    StopCode,
    SupervisorArtifact,
)


def classify_stop(
    exploration: ExplorationArtifact,
    evaluation: EvaluationArtifact,
) -> SupervisorArtifact:
    """Pure rules: infra blockers beat graph miss; trust gaps → label."""
    case_id = evaluation.case_id

    zoekt_blockers = [b for b in exploration.blockers if b.kind == BlockerKind.ZOEKT]
    if zoekt_blockers:
        return SupervisorArtifact(
            case_id=case_id,
            stop_code=StopCode.ZOEKT,
            rationale=f"Zoekt blocker: {zoekt_blockers[0].symptom}",
            next_role="none",
            hitl_ticket_ref="hitl_ticket.json",
        )

    inventory_blockers = [
        b for b in exploration.blockers if b.kind == BlockerKind.INVENTORY
    ]
    if inventory_blockers:
        return SupervisorArtifact(
            case_id=case_id,
            stop_code=StopCode.INVENTORY,
            rationale=f"Inventory blocker: {inventory_blockers[0].symptom}",
            next_role="none",
            hitl_ticket_ref="hitl_ticket.json",
        )

    label_blockers = [b for b in exploration.blockers if b.kind == BlockerKind.LABEL]
    if label_blockers:
        return SupervisorArtifact(
            case_id=case_id,
            stop_code=StopCode.LABEL,
            rationale=f"Label blocker: {label_blockers[0].symptom}",
            next_role="none",
            hitl_ticket_ref="hitl_ticket.json",
        )

    if evaluation.trust_hitl in ("no", "partial"):
        return SupervisorArtifact(
            case_id=case_id,
            stop_code=StopCode.LABEL,
            rationale="Trust HITL not satisfied",
            next_role="none",
            hitl_ticket_ref="hitl_ticket.json",
        )

    if evaluation.misleading_risk == "misleading":
        return SupervisorArtifact(
            case_id=case_id,
            stop_code=StopCode.GRAPH,
            rationale="Misleading confident path (must_not violation)",
            next_role="querier",
        )

    if evaluation.path_recovery == "miss":
        return SupervisorArtifact(
            case_id=case_id,
            stop_code=StopCode.GRAPH,
            rationale="Path recovery miss with no infra blockers",
            next_role="querier",
        )

    if evaluation.path_recovery == "partial":
        if evaluation.trust_hitl == "na":
            return SupervisorArtifact(
                case_id=case_id,
                stop_code=StopCode.LABEL,
                rationale="Partial recovery requires trust HITL sign-off",
                next_role="none",
                hitl_ticket_ref="hitl_ticket.json",
            )
        return SupervisorArtifact(
            case_id=case_id,
            stop_code=StopCode.GRAPH,
            rationale="Partial path recovery",
            next_role="querier",
        )

    if evaluation.path_recovery == "hit" and evaluation.misleading_risk == "clean":
        return SupervisorArtifact(
            case_id=case_id,
            stop_code=StopCode.OK,
            rationale="Structural hit+clean",
            next_role="none",
        )

    return SupervisorArtifact(
        case_id=case_id,
        stop_code=StopCode.AMBIGUOUS,
        rationale="Could not classify stop from artifacts",
        next_role="none",
    )
