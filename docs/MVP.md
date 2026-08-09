# MVP wedge (H1)

**P17 cross-repo Zoekt search is shipped** (cycle `cycle-7-post-p7-backlog`, scopes 849, 967–969). Living project plan: `uv run repomagic-shapeup next`.

**P20 commit-aware Zoekt is shipped** (cycle `cycle-8-p20-commit-aware`). Post-P20 backlog is in Shape Up as **P21–P23** on `cycle-9-post-p20-backlog` (conveyor **P21→P22→P23**). Prior conveyor **P14→P18→P19→P16→P17→P20** is complete. Do not order deferred work from this table—use `next`. Evidence map: [DELIVERY_AND_GAPS.md](./DELIVERY_AND_GAPS.md).

## Wedge summary

Go HTTP→DB suite pressure for R2/R3 is proven on fixtures: create, delete, and Get/Read paths hit+clean in-memory and via Neo4j after ingest. Java Spring R4 create/login paths are proven on `r4-spring-slice`. P6 proved operability (ingest CLI) and R2/control store paths.

| Shipped | Deferred / later (Shape Up) |
|---------|------------------|
| P6 ingest CLI + R2/control Neo4j path proof | ~~Commit-aware Zoekt → **P20** (H2)~~ **Shipped** — [P20_ZOEKT_COMMIT_AWARE.md](./P20_ZOEKT_COMMIT_AWARE.md) |
| P7 chi-sqlx Create path (memory + Neo4j) | — |
| P14 multi-lang endgame plan + R4–R6 lock | — |
| P18 Java R4 create/login (memory + Neo4j) | — |
| P9 R2 delete + R3 Get (memory + Neo4j) | — |
| P19 TS/JS R5/R6 path proof (memory + Neo4j) | — |
| P16 incremental Zoekt (cheap reindex + skip) | — |
| P17 cross-repo Zoekt (`repos=` + `SearchHit.repo`) | — |
| P10 R1/R2 config paths (memory + Neo4j) | — |
| P11 eval harness (`repomagic-eval`) | — |
| P12 Zoekt operator hardening | — |
| P13 inventory MCP extensions (`list_imports`, `list_index_runs`) | — |
| P15 dev harness loop (`repomagic-harness`) | — |
| Dual-store build (P5) + MCP handlers | — |

## Dual-store artifacts

| Artifact | Doc | Build status |
|----------|-----|--------------|
| Postgres inventory (`inventory` schema) | [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md) | Shipped (P5 37, 40, 41) |
| Neo4j structure + Postgres `provenance` | [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md) | Shipped (P5 38, 39, 41, 45) |
| Inventory MCP contract | [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) | Handlers shipped (42); P13 extensions (837–839) |
| P13 inventory MCP extensions | [P13_INVENTORY_GRAPH_EXTENSIONS.md](./P13_INVENTORY_GRAPH_EXTENSIONS.md) | `list_imports`, `list_index_runs` |
| Zoekt MCP contract | [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md) | Local deploy + handlers (43); operator hardening [P12_ZOEKT_HARDENING.md](./P12_ZOEKT_HARDENING.md) |
| P12 Zoekt operator hardening | [P12_ZOEKT_HARDENING.md](./P12_ZOEKT_HARDENING.md) | Runbook + HITL error codes |
| P16 incremental Zoekt | [P16_INCREMENTAL_ZOEKT.md](./P16_INCREMENTAL_ZOEKT.md) | Cheap reindex + skip-if-unchanged (845–848) |
| P17 cross-repo Zoekt | [P17_ZOEKT_CROSS_REPO.md](./P17_ZOEKT_CROSS_REPO.md) | Multi-repo `repos=` + `SearchHit.repo` (849, 967–969) |
| Ingest CLI | [INGEST_CLI.md](./INGEST_CLI.md) | Shipped (59) — `uv run repomagic-ingest` |
| R3 path fidelity | [R3_PATH_FIDELITY.md](./R3_PATH_FIDELITY.md) | Shipped Create (75–77); Get via P9 |
| P9 remaining HTTP→DB paths | [P9_PATH_FIDELITY.md](./P9_PATH_FIDELITY.md) | Shipped R2 delete + R3 Get (93–97) |
| P10 config-sink pack | [P10_PATH_FIDELITY.md](./P10_PATH_FIDELITY.md) | Shipped R1 Settings + R2 config→DB open (100–112) |
| P11 eval harness | [P11_EVAL_HARNESS.md](./P11_EVAL_HARNESS.md) | Shipped — `uv run repomagic-eval` |
| P18 R4 path fidelity | [P18_PATH_FIDELITY.md](./P18_PATH_FIDELITY.md) | Shipped create + login (953–956) |
| P15 dev harness loop | [DEV_HARNESS_LOOP.md](./DEV_HARNESS_LOOP.md) | Shipped — `uv run repomagic-harness` |

Dual-store ingest (`ingest_repo`) persists inventory + structure/provenance; structure MCP reads Neo4j + Postgres provenance after ingest.

## Foundation (shipped — not reopened)

The **thin Go path tracer** (P3) answers HTTP handler → DB reachability on real Go repos with honest confidence labels and a scored evaluation suite:

- Eval suite ready-for-scoring (R1–R3 pinned, hand-labeled)
- Parse → extract → import-aware resolve → in-memory persist
- MCP `path` / `callers` / `callees` with confident vs hypothesis
- Go layered HTTP→DB: R2 create/delete + R3 Create/Get paths proven (memory + Neo4j on fixtures)

**FastAPI framework pack (P4, shipped):** R1 login/create paths on `eval/fixtures/r1-fastapi-slice` — [`src/repomagic/stages/python/`](../src/repomagic/stages/python/), tests in [`tests/test_r1_fastapi_labels.py`](../tests/test_r1_fastapi_labels.py).

Structure tool I/O: [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md). Entry/sink discovery: [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md). Stage IR: [STAGE_IR.md](./STAGE_IR.md).

## Languages and frameworks

**Foundation:** Go (R2/R3) + Python FastAPI (R1) + Java Spring (R4) product-proven on fixtures.

**H1 conveyor (Shape Up):** R5/R6 pinned in [EVALUATION_CASES.md](./EVALUATION_CASES.md); Zoekt **P16**, **P17**, and **P20** shipped; H1 conveyor complete. See `uv run repomagic-shapeup next`.

## MCP tools

| Family | Tools | Status |
|--------|-------|--------|
| Structure | `path`, `callers`, `callees` | Neo4j + provenance; R2/R3 Go + R4 Java store proof |
| Inventory | `repo_info`, `list_files`, `find_symbol`, `list_imports`, `list_index_runs` | Postgres query layer + MCP handlers shipped (P5 scope 42; P13 scopes 838–839) |
| Search | `search`, `read_chunk` | Local Zoekt deploy + MCP handlers shipped (P5 scope 43); cheap reindex [P16_INCREMENTAL_ZOEKT.md](./P16_INCREMENTAL_ZOEKT.md); cross-repo [P17_ZOEKT_CROSS_REPO.md](./P17_ZOEKT_CROSS_REPO.md) |

Response contract: separate `confident` vs `hypothesis` on structure claims; inventory answers default to facts.

## Success for the wedge

**P6 product proof (done):** `repomagic-ingest` indexes one checkout end-to-end; R2 wired + control paths via Neo4j MCP.

**P7 R3 path fidelity (done):** chi-sqlx Create path hit+clean in-memory and via Neo4j; layered handler→usecase→repo→sqlx on fixture.

**P9 remaining HTTP→DB paths (proofs done):** R2 delete + R3 Get hit+clean in-memory and via Neo4j — see [P9_PATH_FIDELITY.md](./P9_PATH_FIDELITY.md).

**P10 config-sink pack (proofs done):** R1 Settings + R2 config→DB open hit+clean in-memory and via Neo4j — see [P10_PATH_FIDELITY.md](./P10_PATH_FIDELITY.md).

On the evaluation suite (foundation), R2 create/delete, R3 Create/Get, and R1/R2 config cases are hit+clean on fixture slices.

## Related docs

- [CHARTER.md](./CHARTER.md) — success criteria and methodology
- [ARCHITECTURE.md](./ARCHITECTURE.md) — system shape and § Current wedge
- [R3_PATH_FIDELITY.md](./R3_PATH_FIDELITY.md) — P7 fixture + path-proof plan
- [P10_PATH_FIDELITY.md](./P10_PATH_FIDELITY.md) — P10 R1 Settings + R2 config→DB open
- [INGEST_CLI.md](./INGEST_CLI.md) — P6 ingest CLI
- [EVALUATION_CASES.md](./EVALUATION_CASES.md) — suite instrument (P1)
- [FAILURE_ANALYSIS.md](./FAILURE_ANALYSIS.md) — trap list
