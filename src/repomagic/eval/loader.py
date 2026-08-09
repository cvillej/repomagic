"""Load and validate eval/suite.yaml."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from repomagic.mcp.contract import SymbolRef
from repomagic.stages.ir import Location

READY_CASE_IDS = frozenset(
    {
        "ctrl-same-file-chain",
        "r1-http-login-db",
        "r1-http-create-item-db",
        "r1-config-settings",
        "r2-http-create-task-db",
        "r2-http-delete-task-db",
        "r2-config-db-open",
        "r3-http-resource-store",
        "r3-http-book-get-store",
        "r4-http-create-article-db",
        "r4-http-login-db",
        "r5-http-create-article-db",
        "r5-name-collision-guard",
        "r6-http-create-article-db",
    }
)


class PathRecovery(StrEnum):
    HIT = "hit"
    PARTIAL = "partial"
    MISS = "miss"


class MisleadingRisk(StrEnum):
    CLEAN = "clean"
    MISLEADING = "misleading"


class FixtureSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    repo_key: str
    language: Literal["go", "python", "java", "typescript"]
    files: list[str] = Field(min_length=1)


class PathSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entry: SymbolRef
    toward: list[str] | None = None
    max_hops: int = 32
    max_paths: int = 10
    include_hypotheses: bool = False


class ExpectSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbols: list[str] = Field(default_factory=list)
    substrings: list[str] = Field(default_factory=list)
    min_hops: int | None = None
    sink_symbol_contains: str | None = None
    require_db_sink: bool = False
    require_config_sink: bool = False


class EvalCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    fixture: FixtureSpec
    path: PathSpec
    expect: ExpectSpec
    must_not_substrings: list[str] = Field(default_factory=list)
    partial_ok: bool = False
    stop_on_miss: bool = False


class EvalSuite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    suite_version: str
    cases: list[EvalCase] = Field(min_length=1)


def default_suite_path(repo_root: Path | None = None) -> Path:
    from repomagic.config import find_repo_root

    root = repo_root or find_repo_root()
    return root / "eval" / "suite.yaml"


def load_suite(path: Path | None = None) -> EvalSuite:
    """Load suite YAML and validate ready-for-scoring case ids."""
    suite_path = path or default_suite_path()
    raw = yaml.safe_load(suite_path.read_text(encoding="utf-8"))
    suite = EvalSuite.model_validate(raw)
    case_ids = {case.id for case in suite.cases}
    missing = READY_CASE_IDS - case_ids
    if missing:
        msg = f"Suite missing ready-for-scoring cases: {sorted(missing)}"
        raise ValueError(msg)
    extra = case_ids - READY_CASE_IDS
    if extra:
        msg = f"Suite contains unknown case ids: {sorted(extra)}"
        raise ValueError(msg)
    return suite


def entry_location(case: EvalCase) -> Location | None:
    entry = case.path.entry
    return entry.location
