from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from repomagic.shapeup.models import (
    Bet,
    BetDecision,
    CircuitBreaker,
    Cycle,
    CyclePhase,
    Horizon,
    Pitch,
    Scope,
    ScopeStatus,
)


@dataclass
class NextScope:
    scope_id: int
    bet_id: int
    pitch_external_id: str | None
    pitch_title: str
    scope_name: str
    status: ScopeStatus
    reason: str


@dataclass
class StatusSummary:
    current_cycle: Cycle | None
    h1_bets: list[Bet]
    open_rabbit_holes: list[str]


def get_horizon_by_code(session: Session, code: str) -> Horizon | None:
    return session.scalar(select(Horizon).where(Horizon.code == code))


def get_current_cycle(session: Session) -> Cycle | None:
    for phase in (CyclePhase.BUILDING, CyclePhase.COOLDOWN, CyclePhase.SHAPING):
        cycle = session.scalar(
            select(Cycle)
            .where(Cycle.phase == phase)
            .order_by(Cycle.starts_on.desc())
            .limit(1)
        )
        if cycle is not None:
            return cycle
    return None


def list_cycles(session: Session) -> list[Cycle]:
    return list(session.scalars(select(Cycle).order_by(Cycle.starts_on.desc())).all())


def get_status_summary(session: Session) -> StatusSummary:
    current_cycle = get_current_cycle(session)
    h1 = get_horizon_by_code(session, "H1")
    h1_bets: list[Bet] = []

    if h1 and current_cycle:
        stmt = (
            select(Bet)
            .join(Pitch)
            .where(
                Bet.cycle_id == current_cycle.id,
                Bet.decision == BetDecision.BET,
                Pitch.horizon_id == h1.id,
                Bet.circuit_breaker == CircuitBreaker.IN_PROGRESS,
            )
            .options(
                joinedload(Bet.pitch),
                joinedload(Bet.scopes).joinedload(Scope.hill_updates),
            )
        )
        h1_bets = list(session.scalars(stmt).unique().all())

    open_rabbit_holes: list[str] = []
    for bet in h1_bets:
        if bet.pitch.rabbit_holes_md:
            open_rabbit_holes.append(f"{bet.pitch.external_id or bet.pitch.title}: see pitch rabbit holes")

    return StatusSummary(
        current_cycle=current_cycle,
        h1_bets=h1_bets,
        open_rabbit_holes=open_rabbit_holes,
    )


def get_next_scopes(session: Session, limit: int = 10) -> list[NextScope]:
    summary = get_status_summary(session)
    results: list[NextScope] = []

    priority = {
        ScopeStatus.UPHILL: 0,
        ScopeStatus.UNSTARTED: 1,
        ScopeStatus.DOWNHILL: 2,
    }

    for bet in summary.h1_bets:
        pitch = bet.pitch
        scopes = sorted(
            [s for s in bet.scopes if s.status not in (ScopeStatus.DONE, ScopeStatus.CUT)],
            key=lambda s: (priority.get(s.status, 99), s.sort_order),
        )
        for scope in scopes[:limit]:
            reason = {
                ScopeStatus.UPHILL: "Resolve unknowns first (uphill).",
                ScopeStatus.UNSTARTED: "Scope not started.",
                ScopeStatus.DOWNHILL: "Continue execution (downhill).",
            }.get(scope.status, "Active scope.")
            results.append(
                NextScope(
                    scope_id=scope.id,
                    bet_id=bet.id,
                    pitch_external_id=pitch.external_id,
                    pitch_title=pitch.title,
                    scope_name=scope.name,
                    status=scope.status,
                    reason=reason,
                )
            )
            if len(results) >= limit:
                return results

    return results


def list_pitches(session: Session, horizon_code: str | None = None) -> list[Pitch]:
    stmt = select(Pitch).order_by(Pitch.external_id, Pitch.title)
    if horizon_code:
        stmt = stmt.join(Horizon).where(Horizon.code == horizon_code)
    return list(session.scalars(stmt).all())


def get_pitch_by_external_id(session: Session, external_id: str) -> Pitch | None:
    return session.scalar(select(Pitch).where(Pitch.external_id == external_id))


def list_bets(session: Session, cycle_name: str | None = None) -> list[Bet]:
    stmt = select(Bet).join(Pitch).join(Cycle).order_by(Bet.decided_at.desc())
    if cycle_name:
        stmt = stmt.where(Cycle.name == cycle_name)
    return list(session.scalars(stmt).all())
