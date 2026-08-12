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
- Schema-specific SQL, reference DDL, and notes go **inside** that directory (e.g. `schema/inventory/README.md`).
- Alembic migrations live in [`alembic/versions/`](../alembic/versions/) but are tied to a schema via migration code.
- Do **not** place unrelated schemas in a flat `schema/` root.

## 3NF default

We use **Third Normal Form (3NF)** for relational schemas unless there is a documented, approved reason not to.

**Approved exception (H2 scope 33):** the **structure store** is graph-native (**Neo4j Community Edition**). Provenance and inventory remain 3NF Postgres (`provenance`, `inventory`). See [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md) and Shape Up decision log on scope 33.

If you believe denormalization, document storage, or other non-3NF relational modeling is warranted:

1. **Stop** before implementing.
2. **Prompt the user** for explicit approval with a short rationale.
3. Record the decision in circleai (project planning repo) when approved.

## Project planning (CircleAI)

RepoPlan **source of record** is git under [`.circleai/`](../.circleai/) in this repo (migrated from Shape Up Postgres). Do **not** use `repomagic-shapeup next` or markdown roadmaps as authoritative plan state.

| What | Where |
|------|-------|
| Plan SOR | `.circleai/` (pitches, slices, dispatch) |
| MCP server | [circleai](https://github.com/cvillej/circleai) — run `circleai-mcp` with **`cwd` = this repo** |
| Agent guide | `~/dev/circleai/docs/agent-intro.md` |
| Migration map | `~/dev/circleai/docs/shapeup-to-circleai.md` |

### Cursor MCP setup

Merge [docs/examples/mcp.circleai.json](./examples/mcp.circleai.json) into Cursor MCP settings. Point `command`/`args` at your circleai checkout; keep `cwd` on **this repo**.

### Agent loop

1. Call MCP `orient` before product work.
2. Follow WorkOrder `action` exactly.
3. When `await_dispatch`: tell the human to run `uv run --directory ~/dev/circleai circleai arm-dispatch --repo . --expected-revision <n>`.
4. Only call `start_slice` when WorkOrder action is `start_slice` (after human arm).

### Git hooks

One-time per clone (from repo root):

```bash
uv run --directory ~/dev/circleai circleai hooks install --repo .
```

### Current focus (post-migration)

Active bet **P21** (Neo4j `:IMPORTS`). Remaining slice **978** — docs closeout (DELIVERY_AND_GAPS, ARCHITECTURE, CHARTER, GRAPH_SCHEMA). Human must **arm** slice 978 before agent implementation.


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
