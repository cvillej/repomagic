"""Suite report models and formatting."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from repomagic.eval.loader import MisleadingRisk, PathRecovery


@dataclass(frozen=True)
class CaseScore:
    case_id: str
    path_recovery: PathRecovery
    misleading_risk: MisleadingRisk
    reasons: list[str] = field(default_factory=list)
    hop_count: int = 0
    path_count: int = 0


@dataclass(frozen=True)
class SuiteReport:
    suite_version: str
    cases: list[CaseScore] = field(default_factory=list)
    stopped_early: bool = False
    stop_reason: str | None = None

    @property
    def hit_count(self) -> int:
        return sum(1 for case in self.cases if case.path_recovery == PathRecovery.HIT)

    @property
    def partial_count(self) -> int:
        return sum(1 for case in self.cases if case.path_recovery == PathRecovery.PARTIAL)

    @property
    def miss_count(self) -> int:
        return sum(1 for case in self.cases if case.path_recovery == PathRecovery.MISS)

    @property
    def misleading_count(self) -> int:
        return sum(1 for case in self.cases if case.misleading_risk == MisleadingRisk.MISLEADING)

    def failed(self) -> bool:
        return self.miss_count > 0 or self.misleading_count > 0


def format_text(report: SuiteReport) -> str:
    lines = [
        f"Suite {report.suite_version}",
        (
            f"  hit={report.hit_count} partial={report.partial_count} "
            f"miss={report.miss_count} misleading={report.misleading_count}"
        ),
    ]
    if report.stopped_early and report.stop_reason:
        lines.append(f"  stopped early: {report.stop_reason}")
    lines.append("")
    for case in report.cases:
        line = f"  {case.case_id}: {case.path_recovery.value} / {case.misleading_risk.value}"
        if case.hop_count:
            line += f" ({case.hop_count} hops, {case.path_count} paths)"
        lines.append(line)
        for reason in case.reasons:
            lines.append(f"    - {reason}")
    return "\n".join(lines)


def format_json(report: SuiteReport) -> str:
    payload = {
        "suite_version": report.suite_version,
        "summary": {
            "hit": report.hit_count,
            "partial": report.partial_count,
            "miss": report.miss_count,
            "misleading": report.misleading_count,
            "failed": report.failed(),
        },
        "stopped_early": report.stopped_early,
        "stop_reason": report.stop_reason,
        "cases": [asdict(case) for case in report.cases],
    }
    for case in payload["cases"]:
        case["path_recovery"] = case["path_recovery"].value
        case["misleading_risk"] = case["misleading_risk"].value
    return json.dumps(payload, indent=2)
