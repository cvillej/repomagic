# MVP wedge (H1)

Current build focus is **dual-store completion** (Postgres inventory + Neo4j graph, with MCP contracts sketched). This doc aligns charter and architecture with what we are building **now**. Living project plan: `uv run repomagic-shapeup next`.

## Wedge summary

Complete the **dual store** product shape: Postgres 3NF inventory, Neo4j structure store + Postgres provenance, and MCP tool contracts for inventory and Zoekt search. Go path fidelity (P3) is the proven foundation; this wedge shapes and documents the stores and agent surfaces before build scopes land migrations, writers, and live MCP handlers.

| In scope (H1) | Out of scope (defer / cut) |
|---------------|----------------------------|
| Postgres 3NF inventory schema sketch | Alembic migration, SQLAlchemy models, ingest writers |
| Neo4j graph + Postgres provenance schema sketch | Neo4j/Postgres writers; replace in-memory graph |
| Inventory MCP tool contract (`repo_info`, `list_files`, `find_symbol`) | Live inventory MCP handlers |
| Zoekt MCP tool contract (`search`, `read_chunk`) | Production Zoekt deploy; live search MCP handlers |
| MVP / architecture / charter wedge docs alignment | Barium runtime tracing (cut) |
| Go path tracer + eval suite (shipped foundation) | FastAPI framework pack (P4) |
| Structure MCP `path` / `callers` / `callees` (in-memory) | Incremental index at scale; multi-language parity |

## Dual-store artifacts (shaped)

| Artifact | Doc |
|----------|-----|
| Postgres inventory (`inventory` schema) | [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md) |
| Neo4j structure + Postgres `provenance` | [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md) |
| Inventory MCP contract | [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) |
| Zoekt MCP contract | [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md) |

Sketches and contracts are **accepted for shaping**; runtime implementation (migrations, writers, handlers, Zoekt deploy) is explicitly **not** claimed done by this wedge.

## Foundation (shipped — not reopened)

The **thin Go path tracer** (P3) answers HTTP handler → DB reachability on real Go repos with honest confidence labels and a scored evaluation suite:

- Eval suite ready-for-scoring (R1–R3 pinned, hand-labeled)
- Parse → extract → import-aware resolve → in-memory persist
- MCP `path` / `callers` / `callees` with confident vs hypothesis
- Go layered HTTP→DB (R2, R3); same-file control + name-collision guard

Structure tool I/O: [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md). Entry/sink discovery: [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md). Stage IR: [STAGE_IR.md](./STAGE_IR.md).

## Languages and frameworks

**Foundation:** Go only — layered HTTP → service → repository/DB (R2, R3).

**Follow-on (later bet):** Python FastAPI (R1) after Go cases hit+clean or honest unresolved (P4).

**Later:** Express/RealWorld (R4/R5); eval harness specialist agents at scale.

## Kill criteria (circuit breakers)

Stop and reshape (do not extend the bet) if:

1. **Dual-store sketches:** inventory or graph schema cannot map ARCHITECTURE § Postgres / graph bullets without inventing ad-hoc entities.
2. **MCP contracts:** inventory or Zoekt contracts cannot answer ARCHITECTURE example agent questions without inventing ad-hoc fields.
3. **Scope creep:** building Alembic migrations, Neo4j writers, live inventory/Zoekt MCP handlers, or barium before dual-store build scopes are explicitly bet.

On kill: record decision in Shape Up, narrow scope or pivot store design, re-pitch at betting table.

## MCP tools

| Family | Tools | Status |
|--------|-------|--------|
| Structure | `path`, `callers`, `callees` | Shipped (in-memory); [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md) |
| Inventory | `repo_info`, `list_files`, `find_symbol` | Contract sketched; [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) |
| Search | `search`, `read_chunk` | Contract sketched; [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md) |

Response contract: separate `confident` vs `hypothesis` on structure claims; inventory answers default to facts.

## Success for the wedge

Pitch **H2-dual-store** done-when for this shaping phase:

- Postgres 3NF inventory schema + graph persistence schema sketched and accepted
- Inventory and Zoekt MCP tool contracts sketched
- MVP and architecture docs reflect dual-store as current H1 wedge
- Barium cut / optional later

On the evaluation suite (foundation), R2/R3 Go HTTP→DB cases remain `hit` or honest `partial` with `clean` misleading risk.

## Related docs

- [CHARTER.md](./CHARTER.md) — success criteria and methodology
- [ARCHITECTURE.md](./ARCHITECTURE.md) — system shape and § Current wedge
- [EVALUATION_CASES.md](./EVALUATION_CASES.md) — suite instrument (P1)
- [FAILURE_ANALYSIS.md](./FAILURE_ANALYSIS.md) — trap list
