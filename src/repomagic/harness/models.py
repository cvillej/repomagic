"""Pydantic models for dev harness loop artifacts."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StopCode(StrEnum):
    OK = "ok"
    GRAPH = "graph"
    ZOEKT = "zoekt"
    INVENTORY = "inventory"
    LABEL = "label"
    AMBIGUOUS = "ambiguous"


class BlockerKind(StrEnum):
    ZOEKT = "zoekt"
    INVENTORY = "inventory"
    LABEL = "label"
    OTHER = "other"


class RunMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    case_id: str
    suite_version: str = "0.2.3"
    started_at: datetime = Field(default_factory=lambda: datetime.now(tz=UTC))


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str
    location: str | None = None
    evidence: str | None = None


class ToolTrace(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: str
    args_summary: str
    outcome: Literal["ok", "empty", "error"]
    note: str | None = None


class Blocker(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: BlockerKind
    symptom: str
    tool: str
    repro: str


class ExplorationArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["explorer"] = "explorer"
    case_id: str
    repo: str
    findings: list[Finding] = Field(default_factory=list)
    tool_traces: list[ToolTrace] = Field(default_factory=list)
    blockers: list[Blocker] = Field(default_factory=list)


class QueryArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["querier"] = "querier"
    case_id: str
    repo: str
    path_count: int = 0
    best_hop_count: int = 0
    has_db_sink: bool = False
    has_config_sink: bool = False
    unresolved_count: int = 0
    notes: str | None = None


class EvaluationArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["evaluator"] = "evaluator"
    case_id: str
    path_recovery: Literal["hit", "partial", "miss"]
    misleading_risk: Literal["clean", "misleading"]
    trust_hitl: Literal["yes", "partial", "no", "na"] = "na"
    reasons: list[str] = Field(default_factory=list)
    hop_count: int = 0


class SupervisorArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["supervisor"] = "supervisor"
    case_id: str
    stop_code: StopCode
    rationale: str
    next_role: Literal["explorer", "querier", "evaluator", "none"] = "none"
    hitl_ticket_ref: str | None = None


class HitlTicket(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticket_id: str
    kind: Literal["zoekt", "inventory", "label"]
    severity: Literal["blocker", "major", "minor"] = "blocker"
    case_id: str
    symptom: str
    tool: str
    repro: str
    evidence_paths: list[str] = Field(default_factory=list)
