# Agent Notes

Conventions for agents working in this repository.

## Plan-mode questions (HARD STOP)

If AskQuestion / “ask user” UI is unavailable or errors while you need a clarifying decision: **stop**, print the question in chat, and **do not** invent defaults or continue the plan until the user replies.

Cursor rule (always applied, read first): [`.cursor/rules/00-plan-mode-questions.mdc`](../.cursor/rules/00-plan-mode-questions.mdc)

## Configuration

**Always use `.env`; never rely on shell environment variables.**

| Rule | Detail |
|------|--------|
| Source of truth | Repository root [`.env`](../.env) (copy from [`.env.example`](../.env.example)) |
| Python | [`src/repomagic/config.py`](../src/repomagic/config.py) via `get_settings()` — loads `.env` only, not `os.environ` |
| Docker | `docker compose --env-file .env -f docker/compose.yml ...` from repo root |
| New variables | Add to `.env.example`, `Settings`, README setup table; never hardcode in code |
| Strategy doc | [CONFIGURATION.md](./CONFIGURATION.md) |

Cursor rule: [`.cursor/rules/configuration.mdc`](../.cursor/rules/configuration.mdc)

## Implementation language (Python default)

New product code defaults to **Python** under `src/repomagic/`. Analyzing Go or other source languages does not require implementing the analyzer in that language.

Before introducing Go, Rust, TypeScript, or any other language for new work: **stop**, explain briefly, **prompt the user**, and wait for approval.

Cursor rule: [`.cursor/rules/python-default.mdc`](../.cursor/rules/python-default.mdc)

## Schema layout

Relational Postgres schemas live under [`schema/<schema_name>/`](../schema/).

- Each Postgres subdirectory is named after the schema it represents (e.g. `schema/inventory/`, `schema/provenance/`).
- Neo4j reference Cypher (constraints, indexes) lives under [`schema/graph/`](../schema/graph/) — not a Postgres schema.
- Schema-specific SQL, reference DDL, and notes go **inside** that directory (e.g. `schema/shapeup/README.md`).
- Alembic migrations live in [`alembic/versions/`](../alembic/versions/) but are tied to a schema via migration code.
- Do **not** place unrelated schemas in a flat `schema/` root.

## 3NF default

We use **Third Normal Form (3NF)** for relational schemas unless there is a documented, approved reason not to.

**Approved exception (H2 scope 33):** the **structure store** is graph-native (**Neo4j Community Edition**). Provenance and inventory remain 3NF Postgres (`provenance`, `inventory`). See [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md) and Shape Up decision log on scope 33.

If you believe denormalization, document storage, or other non-3NF relational modeling is warranted:

1. **Stop** before implementing.
2. **Prompt the user** for explicit approval with a short rationale.
3. Record the decision in the `shapeup` decision log if approved.

## Shape Up project tracking

Product and project planning state lives in Postgres schema **`shapeup`**.

- Source of truth: the database, accessed via [`src/repomagic/shapeup/`](../src/repomagic/shapeup/) (library + CLI).
- **What’s next:** run `uv run repomagic-shapeup next`; answer with the **Answer** work line (not shell ceremony). Auto-run `cycle activate` gates immediately—including under Cursor Plan mode (do not defer unlock to implementation); never auto `bet place`. `cycle activate` unlocks only the next deps-satisfied STOPPED bet. Post-P7 H1 conveyor is seeded by `ensure_post_p7_backlog_plan` (**P14→P18→P19→P16→P17→P20**). Post-P20 conveyor is seeded by `ensure_post_p20_backlog_plan` (**P21→P22→P23**). Cursor rule: [`.cursor/rules/shapeup-whats-next.mdc`](../.cursor/rules/shapeup-whats-next.mdc).
- **Scope closeout:** after shipping a scope deliverable, include `Closes-Scope: <id>` in the scope-completing commit message; the git `commit-msg` hook runs `scope close-from-commit-msg` automatically. You may still run `uv run repomagic-shapeup scope close <id>` manually before commit. Verify `scope list` shows `done` and `next` moved off that scope **before claiming complete**. `decision record` alone is not closeout. Endgame order: tests green → plan review → git commit with `Closes-Scope: N` → hook closes + verify `next` → push. If `next` repeats work whose artifact already exists, run `uv run repomagic-shapeup audit` (or `doctor` for errors only), compare docs strikethroughs / artifact paths with `scope list`, then `scope close` — do not re-shape without user confirmation. Debug closeout history with `decision list --scope-id N`. Cursor rule: [`.cursor/rules/shapeup-scope-closeout.mdc`](../.cursor/rules/shapeup-scope-closeout.mdc).
- **Plan review (pre-commit):** after tests pass, ask whether discoveries require Shape Up updates (fixtures, scope descriptions, cuts, new rabbit holes). Propose concrete CLI/doc changes; confirm with user before adding scopes or changing bets. If none, note "no plan update" in closeout note or commit subject. Run before the scope-completing commit. Cursor rule: [`.cursor/rules/shapeup-plan-review.mdc`](../.cursor/rules/shapeup-plan-review.mdc).
- **Git hooks:** install with `uv run repomagic-shapeup hooks install` (sets `core.hooksPath` to `.githooks`). Scope-completing commits **must** include a `Closes-Scope: <id>` trailer; the hook is idempotent for already-`done` scopes.
- **Tests:** Shape Up pytest modules use transactional rollback (`shapeup_session`); they must not commit mutations to the planning database.
- Do not maintain parallel markdown roadmaps as authoritative state.
- Pitch sequencing uses `shapeup.pitch_dependency` (not DecisionLog prose).
- See [SHAPEUP.md](./SHAPEUP.md) for compose, migrate, and CLI usage.

## Infrastructure

- Local Postgres + Neo4j: [`docker/compose.yml`](../docker/compose.yml)
- All connection settings: `.env` (see [CONFIGURATION.md](./CONFIGURATION.md))

## Dev harness loop (P15)

Improve repomagic via **development-only** Cursor roles — not product UX.

- Contract: [DEV_HARNESS_LOOP.md](./DEV_HARNESS_LOOP.md)
- CLI: `uv run repomagic-harness new-run|validate|status|classify`
- Cursor rules: `.cursor/rules/harness-*.mdc` (Explorer, Querier, Evaluator, Supervisor)
- **Do not** implement product-time multi-agent path answers; use MCP tools at runtime.
- Zoekt/inventory failures → HITL ticket (`zoekt` / `inventory` stop codes), not silent graph workarounds.

## Contract source of truth (MCP + IR)

**Decision:** Pydantic models are the **executable, field-level source of truth** for MCP tool I/O. MCP `tools/list` JSON Schema is **derived** from those models (via typed `@mcp.tool` signatures). Markdown contract docs are **narrative** — semantics, workflows, examples — not a second schema to keep in sync by hand.

**What this means for agents:**

| Situation | Do this | Not this |
|-----------|---------|----------|
| New MCP tool or field | Edit `src/repomagic/mcp/*_contract.py` first | Add OpenAPI, OpenAI tool specs, or hand-written JSON Schema as SoT |
| MCP registration | `@mcp.tool(..., entry: SymbolRef, ...)` so advertised schema matches validation | `entry: dict[str, Any]` (advertises `additionalProperties: true`) |
| Docs | Update `docs/*_CONTRACT.md` for meaning and examples | Duplicate every field in markdown tables as if docs were authoritative |
| Checked-in JSON | Regenerate `schema/mcp/*.json` with `uv run repomagic-mcp-export-schemas` | Edit export files by hand |
| Full IR | Keep [STAGE_IR.md](./STAGE_IR.md) + `stages/ir.py` | Generate JSON Schema for every IR type without a consumer |

**Why we chose this:** Repomagic’s product surface is **stdio MCP**, not REST. OpenAPI solves HTTP APIs; maintaining it alongside Pydantic would be a third copy of the same shapes. The high-leverage bug was **advertised schema weaker than runtime validation** — clients sent objects that passed `tools/list` but failed `model_validate`. Typed tool signatures fix that.

**Verification after contract changes:** `tests/test_mcp_advertised_schemas.py`, `tests/test_mcp_schema_export.py`, and existing `test_*_mcp_contract.py` round-trips.

Full ADR: [CONTRACT_SOT.md](./CONTRACT_SOT.md). Cursor rule: [`.cursor/rules/contract-sot.mdc`](../.cursor/rules/contract-sot.mdc).
