# MVP wedge (H1)

**P5 dual-store build is shipped** (cycle `cycle-4-dual-store-build`, scopes 37–45). **Next shaped bet:** **dual-store product proof** (pitch **P6**, cycle `cycle-5-product-proof`) — operator ingest CLI + path fidelity proof through Neo4j on the eval suite. Living project plan: `uv run repomagic-shapeup next`.

## Wedge summary

Prove the dual store is **usable and trustworthy**: one command indexes a checkout (inventory + structure + Zoekt); MCP path answers on Neo4j match in-memory R2/control expectations. Go path fidelity (P3) and FastAPI pack (P4) are shipped foundations on fixture slices.

| Shipped (P5 + foundation) | Next (P6 bet) | Deferred / later |
|---------------------------|---------------|------------------|
| Inventory + provenance models, writers, ingest orchestration | `repomagic-ingest` CLI | Barium (cut) |
| Neo4j structure MCP + inventory/Zoekt handlers | Dual-store R2 + control path proof tests | Production Zoekt hardening |
| Go tracer + eval suite (P3); FastAPI pack (P4) | MVP/ARCHITECTURE wedge update | Incremental index at scale |
| H2 schema sketches + MCP contracts | | R3 chi-sqlx full path (cut from P6) |
| | | R4/R5; eval harness at scale; config-sink pack |

## Dual-store artifacts

| Artifact | Doc | Build status |
|----------|-----|--------------|
| Postgres inventory (`inventory` schema) | [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md) | Shipped (P5 37, 40, 41) |
| Neo4j structure + Postgres `provenance` | [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md) | Shipped (P5 38, 39, 41, 45) |
| Inventory MCP contract | [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) | Handlers shipped (42) |
| Zoekt MCP contract | [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md) | Local deploy + handlers shipped (43) |
| Ingest CLI contract | [INGEST_CLI.md](./INGEST_CLI.md) | Shipped (59) — `uv run repomagic-ingest` |

Dual-store ingest (`ingest_repo`) persists inventory + structure/provenance; structure MCP reads Neo4j + Postgres provenance after ingest. Zoekt indexing remains a separate library call until P6 CLI ships.

## Foundation (shipped — not reopened)

The **thin Go path tracer** (P3) answers HTTP handler → DB reachability on real Go repos with honest confidence labels and a scored evaluation suite:

- Eval suite ready-for-scoring (R1–R3 pinned, hand-labeled)
- Parse → extract → import-aware resolve → in-memory persist
- MCP `path` / `callers` / `callees` with confident vs hypothesis
- Go layered HTTP→DB (R2, R3); same-file control + name-collision guard

**FastAPI framework pack (P4, shipped):** R1 login/create paths on `eval/fixtures/r1-fastapi-slice` — [`src/repomagic/stages/python/`](../src/repomagic/stages/python/), tests in [`tests/test_r1_fastapi_labels.py`](../tests/test_r1_fastapi_labels.py).

Structure tool I/O: [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md). Entry/sink discovery: [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md). Stage IR: [STAGE_IR.md](./STAGE_IR.md).

## Languages and frameworks

**Foundation:** Go (R2, R3) + Python FastAPI (R1, P4 shipped on slices).

**Later:** Express/RealWorld (R4/R5); eval harness specialist agents at scale; R3 full path on pinned go8.

## Kill criteria (P6 circuit breakers)

Stop and reshape (do not extend the bet) if:

1. **Ingest CLI:** cannot run dual-store + Zoekt index for one local checkout without inventing ad-hoc config beyond `.env`.
2. **Store path proof:** Neo4j MCP after ingest cannot match R2 wired hit+clean or control expectations already green in-memory.
3. **Scope creep:** barium, production Zoekt hardening, incremental/1000-repo benchmarks, R3 full path, or config-sink pack before P6 appetite allows.

On kill: record decision in Shape Up, narrow scope, re-pitch at betting table.

## MCP tools

| Family | Tools | Status |
|--------|-------|--------|
| Structure | `path`, `callers`, `callees` | Neo4j + provenance query path shipped (P5 scope 45) |
| Inventory | `repo_info`, `list_files`, `find_symbol` | Postgres query layer + MCP handlers shipped (P5 scope 42) |
| Search | `search`, `read_chunk` | Local Zoekt deploy + MCP handlers shipped (P5 scope 43) |

Response contract: separate `confident` vs `hypothesis` on structure claims; inventory answers default to facts.

## Success for the wedge

**P5 build (done):** migrations apply; writers persist inventory + structure/provenance; ingest orchestration + Neo4j-backed structure MCP + live inventory/Zoekt handlers answer contract examples against local stores.

**P6 product proof (shipped):** `repomagic-ingest` indexes one checkout end-to-end; automated tests prove R2 wired + control paths via Neo4j MCP; docs reflect P6 wedge complete.

On the evaluation suite (foundation), R2 wired create path is hit+clean in-memory; R3 remains label-only until a later bet.

## Related docs

- [CHARTER.md](./CHARTER.md) — success criteria and methodology
- [ARCHITECTURE.md](./ARCHITECTURE.md) — system shape and § Current wedge
- [INGEST_CLI.md](./INGEST_CLI.md) — P6 ingest CLI + path-proof test plan
- [EVALUATION_CASES.md](./EVALUATION_CASES.md) — suite instrument (P1)
- [FAILURE_ANALYSIS.md](./FAILURE_ANALYSIS.md) — trap list
