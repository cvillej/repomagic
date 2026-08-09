# MVP wedge (H1)

Current build focus is **dual-store build** (pitch **P5**, cycle `cycle-4-dual-store-build`). H2 shaping (schemas + MCP contracts) is done; P5 scopes 37–45 shipped the dual-store runtime: Alembic migrations, SQLAlchemy models, writer libraries, dual-store ingest orchestration (`ingest_repo`), Neo4j-backed structure MCP, and live inventory/Zoekt MCP handlers against local stores. Living project plan: `uv run repomagic-shapeup next`.

## Wedge summary

Complete the **dual store** runtime: Postgres 3NF inventory, Neo4j structure store + Postgres provenance, and live MCP surfaces for structure, inventory, and Zoekt search. Go path fidelity (P3) is the proven foundation.

| Shipped (P5 37–45) | Deferred / later |
|---------------------|----------------------|
| Inventory Alembic + SQLAlchemy models | Barium runtime tracing (cut) |
| Provenance Alembic + SQLAlchemy models | FastAPI framework pack (P4); incremental index at scale |
| Neo4j schema + structure writers | Production Zoekt hardening |
| Inventory ingest writers | |
| Dual-store ingest orchestration (`ingest_repo`) | |
| Structure query cutover — Neo4j-backed MCP (scope 45) | |
| Live inventory MCP handlers (scope 42) | |
| Live Zoekt MCP handlers + local deploy (scope 43) | |
| H2 schema sketches + MCP contracts | |
| Go path tracer + eval suite (P3 foundation) | |

## Dual-store artifacts

| Artifact | Doc | Build status |
|----------|-----|--------------|
| Postgres inventory (`inventory` schema) | [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md) | Models + writers + ingest orchestration shipped (scopes 37, 40, 41) |
| Neo4j structure + Postgres `provenance` | [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md) | Models + writers + ingest orchestration shipped (scopes 38, 39, 41); Neo4j-backed structure MCP shipped (45) |
| Inventory MCP contract | [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) | Handlers shipped (42) — [`src/repomagic/inventory/queries.py`](../src/repomagic/inventory/queries.py), MCP in [`src/repomagic/mcp/server.py`](../src/repomagic/mcp/server.py); tests in [`tests/test_mcp_inventory.py`](../tests/test_mcp_inventory.py) |
| Zoekt MCP contract | [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md) | Local deploy + handlers shipped (43) — [`src/repomagic/zoekt/`](../src/repomagic/zoekt/), Zoekt service in [`docker/compose.yml`](../docker/compose.yml); tests in [`tests/test_mcp_zoekt.py`](../tests/test_mcp_zoekt.py) |

Dual-store ingest (`ingest_repo`) persists inventory + structure/provenance; structure MCP reads Neo4j + Postgres provenance after ingest.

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

1. **Dual-store runtime:** ingest orchestration or Neo4j MCP cutover cannot map ARCHITECTURE § graph bullets without inventing ad-hoc entities.
2. **MCP contracts:** inventory or Zoekt handlers cannot answer contract examples against local stores without inventing ad-hoc fields.
3. **Scope creep:** barium, production Zoekt hardening, or 1000-repo ingest benchmarks before P5 appetite allows.

On kill: record decision in Shape Up, narrow scope or pivot store design, re-pitch at betting table.

## MCP tools

| Family | Tools | Status |
|--------|-------|--------|
| Structure | `path`, `callers`, `callees` | Neo4j + provenance query path shipped (P5 scope 45) — [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md) |
| Inventory | `repo_info`, `list_files`, `find_symbol` | Postgres query layer + MCP handlers shipped (P5 scope 42) — [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) |
| Search | `search`, `read_chunk` | Local Zoekt deploy + MCP handlers shipped (P5 scope 43) — [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md) |

Response contract: separate `confident` vs `hypothesis` on structure claims; inventory answers default to facts.

## Success for the wedge

**H2 shaping (done):** Postgres 3NF inventory schema + graph persistence schema sketched and accepted; inventory and Zoekt MCP tool contracts sketched; MVP and architecture docs reflect dual-store as current H1 wedge; barium cut.

**P5 build (done):** migrations apply; writers persist inventory + structure/provenance; ingest orchestration + Neo4j-backed structure MCP + live inventory/Zoekt handlers answer contract examples against local stores; MVP/ARCHITECTURE/CHARTER updated to build status (scope 44).

On the evaluation suite (foundation), R2/R3 Go HTTP→DB cases remain `hit` or honest `partial` with `clean` misleading risk.

## Related docs

- [CHARTER.md](./CHARTER.md) — success criteria and methodology
- [ARCHITECTURE.md](./ARCHITECTURE.md) — system shape and § Current wedge
- [EVALUATION_CASES.md](./EVALUATION_CASES.md) — suite instrument (P1)
- [FAILURE_ANALYSIS.md](./FAILURE_ANALYSIS.md) — trap list
