from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from repomagic.shapeup.models import (
    Appetite,
    Bet,
    BetDecision,
    CircuitBreaker,
    Cycle,
    CyclePhase,
    DecisionLog,
    HillPhase,
    HillUpdate,
    Pitch,
    PitchStatus,
    Scope,
    ScopeStatus,
)
from repomagic.shapeup.queries import (
    get_current_cycle,
    get_horizon_by_code,
    get_next_scopes,
    get_pitch_by_external_id,
    get_status_summary,
    list_bets,
    list_cycles,
    list_pitches,
)


class ShapeUpService:
    def __init__(self, session: Session):
        self.session = session

    def create_cycle(
        self,
        name: str,
        starts_on: date,
        ends_on: date,
        phase: CyclePhase,
        notes: str | None = None,
    ) -> Cycle:
        cycle = Cycle(
            name=name,
            starts_on=starts_on,
            ends_on=ends_on,
            phase=phase,
            notes=notes,
        )
        self.session.add(cycle)
        self.session.flush()
        return cycle

    def current_cycle(self) -> Cycle | None:
        return get_current_cycle(self.session)

    def list_cycles(self) -> list[Cycle]:
        return list_cycles(self.session)

    def create_pitch(
        self,
        *,
        external_id: str | None,
        title: str,
        problem: str,
        appetite: Appetite,
        horizon_code: str,
        solution_md: str | None = None,
        rabbit_holes_md: str | None = None,
        no_gos_md: str | None = None,
        done_when_md: str | None = None,
        status: PitchStatus = PitchStatus.SHAPED,
    ) -> Pitch:
        horizon = get_horizon_by_code(self.session, horizon_code)
        if horizon is None:
            raise ValueError(f"Unknown horizon code: {horizon_code}")

        pitch = Pitch(
            external_id=external_id,
            title=title,
            problem=problem,
            appetite=appetite,
            horizon_id=horizon.id,
            solution_md=solution_md,
            rabbit_holes_md=rabbit_holes_md,
            no_gos_md=no_gos_md,
            done_when_md=done_when_md,
            status=status,
        )
        self.session.add(pitch)
        self.session.flush()
        return pitch

    def get_pitch(self, external_id: str) -> Pitch | None:
        return get_pitch_by_external_id(self.session, external_id)

    def list_pitches(self, horizon_code: str | None = None) -> list[Pitch]:
        return list_pitches(self.session, horizon_code)

    def place_bet(
        self,
        *,
        pitch_external_id: str,
        cycle_name: str,
        notes: str | None = None,
    ) -> Bet:
        pitch = get_pitch_by_external_id(self.session, pitch_external_id)
        if pitch is None:
            raise ValueError(f"Unknown pitch: {pitch_external_id}")

        cycle = self.session.scalar(select(Cycle).where(Cycle.name == cycle_name))
        if cycle is None:
            raise ValueError(f"Unknown cycle: {cycle_name}")

        bet = Bet(
            pitch_id=pitch.id,
            cycle_id=cycle.id,
            decision=BetDecision.BET,
            circuit_breaker=CircuitBreaker.IN_PROGRESS,
            notes=notes,
        )
        pitch.status = PitchStatus.BET
        self.session.add(bet)
        self.session.flush()
        return bet

    def pass_pitch(
        self,
        *,
        pitch_external_id: str,
        cycle_name: str,
        notes: str | None = None,
    ) -> Bet:
        pitch = get_pitch_by_external_id(self.session, pitch_external_id)
        if pitch is None:
            raise ValueError(f"Unknown pitch: {pitch_external_id}")

        cycle = self.session.scalar(select(Cycle).where(Cycle.name == cycle_name))
        if cycle is None:
            raise ValueError(f"Unknown cycle: {cycle_name}")

        bet = Bet(
            pitch_id=pitch.id,
            cycle_id=cycle.id,
            decision=BetDecision.PASS,
            circuit_breaker=CircuitBreaker.STOPPED,
            notes=notes,
        )
        pitch.status = PitchStatus.SHELVED
        self.session.add(bet)
        self.session.flush()
        return bet

    def list_bets(self, cycle_name: str | None = None) -> list[Bet]:
        return list_bets(self.session, cycle_name)

    def add_scope(
        self,
        *,
        pitch_external_id: str,
        name: str,
        description: str | None = None,
        sort_order: int = 0,
        status: ScopeStatus = ScopeStatus.UNSTARTED,
    ) -> Scope:
        pitch = get_pitch_by_external_id(self.session, pitch_external_id)
        if pitch is None:
            raise ValueError(f"Unknown pitch: {pitch_external_id}")

        bet = self.session.scalar(
            select(Bet)
            .where(
                Bet.pitch_id == pitch.id,
                Bet.decision == BetDecision.BET,
                Bet.circuit_breaker == CircuitBreaker.IN_PROGRESS,
            )
            .order_by(Bet.decided_at.desc())
            .limit(1)
        )
        if bet is None:
            raise ValueError(f"No active bet for pitch: {pitch_external_id}")

        scope = Scope(
            bet_id=bet.id,
            name=name,
            description=description,
            sort_order=sort_order,
            status=status,
        )
        self.session.add(scope)
        self.session.flush()
        return scope

    def cut_scope(self, scope_id: int, note: str | None = None) -> Scope:
        scope = self.session.get(Scope, scope_id)
        if scope is None:
            raise ValueError(f"Unknown scope: {scope_id}")

        scope.status = ScopeStatus.CUT
        if note:
            self.record_hill_update(scope_id=scope_id, phase=HillPhase.DOWNHILL, note=note)
        self.session.flush()
        return scope

    def list_scopes_for_pitch(self, pitch_external_id: str) -> list[Scope]:
        pitch = get_pitch_by_external_id(self.session, pitch_external_id)
        if pitch is None:
            raise ValueError(f"Unknown pitch: {pitch_external_id}")

        bet = self.session.scalar(
            select(Bet)
            .where(Bet.pitch_id == pitch.id, Bet.decision == BetDecision.BET)
            .order_by(Bet.decided_at.desc())
            .limit(1)
        )
        if bet is None:
            return []
        return list(bet.scopes)

    def record_hill_update(
        self,
        *,
        scope_id: int,
        phase: HillPhase,
        note: str | None = None,
        position_pct: int | None = None,
    ) -> HillUpdate:
        scope = self.session.get(Scope, scope_id)
        if scope is None:
            raise ValueError(f"Unknown scope: {scope_id}")

        if phase == HillPhase.UPHILL:
            scope.status = ScopeStatus.UPHILL
        elif phase == HillPhase.DOWNHILL:
            scope.status = ScopeStatus.DOWNHILL

        update = HillUpdate(
            scope_id=scope_id,
            phase=phase,
            note=note,
            position_pct=position_pct,
        )
        self.session.add(update)
        self.session.flush()
        return update

    def mark_scope_done(self, scope_id: int, note: str | None = None) -> Scope:
        scope = self.session.get(Scope, scope_id)
        if scope is None:
            raise ValueError(f"Unknown scope: {scope_id}")

        scope.status = ScopeStatus.DONE
        update = HillUpdate(
            scope_id=scope_id,
            phase=HillPhase.DOWNHILL,
            note=note or "Scope complete.",
            position_pct=100,
        )
        self.session.add(update)
        self.session.flush()
        return scope

    def record_decision(
        self,
        *,
        subject_type: str,
        subject_id: int,
        kind: str,
        body_md: str,
    ) -> DecisionLog:
        entry = DecisionLog(
            subject_type=subject_type,
            subject_id=subject_id,
            kind=kind,
            body_md=body_md,
        )
        self.session.add(entry)
        self.session.flush()
        return entry

    def status(self):
        return get_status_summary(self.session)

    def next_scopes(self, limit: int = 10):
        return get_next_scopes(self.session, limit=limit)

    def seed_repomagic_plan(self) -> None:
        """Seed cycles, pitches, bets, and scopes for the repomagic project."""
        existing = self.session.scalar(select(Pitch).where(Pitch.external_id == "P0"))
        if existing:
            return

        today = datetime.now(tz=UTC).date()
        cycle0 = self.create_cycle(
            name="cycle-0-substrate",
            starts_on=today - timedelta(days=2),
            ends_on=today + timedelta(days=5),
            phase=CyclePhase.BUILDING,
            notes="Shape Up tracking substrate and initial project plan.",
        )

        cycle1 = self.create_cycle(
            name="cycle-1-eval-mvp",
            starts_on=today + timedelta(days=6),
            ends_on=today + timedelta(days=13),
            phase=CyclePhase.SHAPING,
            notes="Next betting table: eval suite + MVP wedge doc.",
        )

        pitches = [
            {
                "external_id": "P0",
                "title": "Tracking substrate",
                "problem": "Need Docker Postgres, shapeup schema, planning module, and seeded plan.",
                "appetite": Appetite.SMALL_BATCH,
                "horizon_code": "H1",
                "solution_md": "Docker compose, Alembic 3NF schema, Python module + CLI, seed P0-P4.",
                "done_when_md": "`repomagic-shapeup status` and `next` work against live Postgres.",
                "status": PitchStatus.BET,
            },
            {
                "external_id": "P1",
                "title": "Eval suite ready-for-scoring",
                "problem": "Evaluation cases are candidates without pinned SHAs or hand labels.",
                "appetite": Appetite.SMALL_BATCH,
                "horizon_code": "H1",
                "solution_md": "Pin R1-R3, hand-label >=8 cases, control + name-collision or deferral.",
                "done_when_md": "suite_version bumped; EVALUATION_CASES checklist complete for R1-R3.",
                "rabbit_holes_md": "Hand-walking framework paths takes longer than expected.",
            },
            {
                "external_id": "P2",
                "title": "MVP wedge + kill criteria",
                "problem": "Scope creep risk without explicit wedge and circuit breakers.",
                "appetite": Appetite.SMALL_BATCH,
                "horizon_code": "H1",
                "solution_md": "Write MVP.md: languages, frameworks, deferrals, kill criteria.",
                "done_when_md": "MVP.md approved with kill criteria for resolution approach.",
            },
            {
                "external_id": "P3",
                "title": "Thin path tracer v0 (Go first)",
                "problem": "Need minimal parse→extract→resolve→MCP path answers before dual-store.",
                "appetite": Appetite.BIG_BATCH,
                "horizon_code": "H1",
                "solution_md": "Import-aware resolve, persist, MCP path/callers with confidence; R2/R3 first.",
                "done_when_md": "Go HTTP→DB case hit+clean or honest unresolved; no dual-store requirement.",
                "no_gos_md": "Postgres product inventory schema, Zoekt, barium until suite pressure demands.",
                "rabbit_holes_md": "Framework entry/sink modeling; false high-confidence edges.",
            },
            {
                "external_id": "P4",
                "title": "FastAPI framework pack",
                "problem": "R1 FastAPI paths need framework-aware resolution after Go wedge.",
                "appetite": Appetite.SMALL_BATCH,
                "horizon_code": "H1",
                "solution_md": "Framework patterns for R1 login/create paths.",
                "done_when_md": "R1 cases move without high-confidence false edges.",
            },
            {
                "external_id": "H2-dual-store",
                "title": "Dual store completion",
                "problem": "Product inventory + graph stores after path fidelity proves out.",
                "appetite": Appetite.BIG_BATCH,
                "horizon_code": "H2",
                "solution_md": "Postgres inventory schema + graph store per ARCHITECTURE.md.",
                "done_when_md": "Only bet after P3 shows Go path fidelity.",
            },
            {
                "external_id": "H3-vision",
                "title": "Trusted local MCP path tracer",
                "problem": "Agents need trustworthy HTTP→DB/config path answers on real repos.",
                "appetite": Appetite.BIG_BATCH,
                "horizon_code": "H3",
                "solution_md": "Eval-driven, pivot-friendly program graph with honest confidence.",
                "done_when_md": "Senior engineer trust on evaluation suite as primary exploration tool.",
            },
        ]

        created: dict[str, Pitch] = {}
        for data in pitches:
            pitch_data = dict(data)
            status = pitch_data.pop("status", PitchStatus.SHAPED)
            pitch = self.create_pitch(**pitch_data, status=status)
            created[pitch.external_id or ""] = pitch

        bet_p0 = self.place_bet(pitch_external_id="P0", cycle_name=cycle0.name)
        self.add_scope(
            pitch_external_id="P0",
            name="Docker Postgres",
            description="docker/compose.yml and healthcheck.",
            sort_order=1,
            status=ScopeStatus.DONE,
        )
        self.add_scope(
            pitch_external_id="P0",
            name="shapeup schema + Alembic",
            description="3NF shapeup schema and initial migration.",
            sort_order=2,
            status=ScopeStatus.DOWNHILL,
        )
        self.add_scope(
            pitch_external_id="P0",
            name="Planning module + CLI",
            description="repomagic.shapeup service and Typer CLI.",
            sort_order=3,
            status=ScopeStatus.DOWNHILL,
        )
        self.add_scope(
            pitch_external_id="P0",
            name="Seed project plan",
            description="P0-P4 pitches, bets, scopes in DB.",
            sort_order=4,
            status=ScopeStatus.UNSTARTED,
        )

        for pitch_id in ("P1", "P2"):
            self.place_bet(pitch_external_id=pitch_id, cycle_name=cycle1.name)

        p3 = created["P3"]
        p3.solution_md = (p3.solution_md or "") + (
            "\n\nVariable scopes when bet:\n"
            "- Same-file control green\n"
            "- Import-aware cross-package edges on R2\n"
            "- Entry + DB sink labels\n"
            "- MCP path tool with confident vs hypothesis\n"
            "- Cut if needed: config sinks, incremental index, second language"
        )

        self.record_decision(
            subject_type="cycle",
            subject_id=cycle1.id,
            kind="betting_table_plan",
            body_md=(
                "Next betting table: P1 + P2 in parallel small batches. "
                "Then P3. P4 only after P3 Go path fidelity. "
                "Do not bet Postgres inventory / Zoekt / barium until P3 suite pressure."
            ),
        )

        _ = bet_p0
