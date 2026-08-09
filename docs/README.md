# Project Documentation

High-fidelity program graph for path tracing — project docs.

**Project plan (source of truth):** Postgres `shapeup` schema. For “what’s next,” run `uv run repomagic-shapeup next` (not this Status section). Do not maintain a parallel markdown roadmap.

## Product

| File | Description |
|------|-------------|
| [CHARTER.md](./CHARTER.md) | Problem definition, success criteria, methodology, measurement, pivot ethos |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | System shape: dual store, agent consumer, confidence vs hypothesis, stages |
| [FAILURE_ANALYSIS.md](./FAILURE_ANALYSIS.md) | Where existing approaches fail; trap list and design implications |
| [MVP.md](./MVP.md) | **Current H1 wedge:** P7–P10 path fidelity (HTTP→DB + config) shipped |
| [DELIVERY_AND_GAPS.md](./DELIVERY_AND_GAPS.md) | Engineering inventory: delivered surfaces, gaps, related files, defects |
| [INGEST_CLI.md](./INGEST_CLI.md) | P6 ingest CLI contract (shipped) |
| [R3_PATH_FIDELITY.md](./R3_PATH_FIDELITY.md) | P7 Create path proof (shipped); Get shipped via P9 |
| [P9_PATH_FIDELITY.md](./P9_PATH_FIDELITY.md) | P9 R2 delete + R3 Get path proofs (shipped) |
| [P10_PATH_FIDELITY.md](./P10_PATH_FIDELITY.md) | P10 R1 Settings + R2 config→DB open path proofs (shipped) |
| [P11_EVAL_HARNESS.md](./P11_EVAL_HARNESS.md) | P11 local suite runner + scoring (`uv run repomagic-eval`) |
| [DEV_HARNESS_LOOP.md](./DEV_HARNESS_LOOP.md) | P15 dev improve loop (Cursor roles, HITL, `repomagic-harness`) |
| [P12_ZOEKT_HARDENING.md](./P12_ZOEKT_HARDENING.md) | P12 Zoekt operator hardening (runbook + HITL error codes); scale → P16/P17 |
| [P16_INCREMENTAL_ZOEKT.md](./P16_INCREMENTAL_ZOEKT.md) | P16 cheap reindex design (per-repo refresh + skip-if-unchanged); implementation → 846–848 |
| [P13_INVENTORY_GRAPH_EXTENSIONS.md](./P13_INVENTORY_GRAPH_EXTENSIONS.md) | P13 inventory MCP extensions (`list_imports`, `list_index_runs`); graph/GDS cut |
| [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md) | v0 MCP structure tools: `path`, `callers`, `callees` request/response contract |
| [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) | v0 MCP inventory tools: `repo_info`, `list_files`, `find_symbol`, `list_imports`, `list_index_runs` |
| [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md) | v0 MCP search tools: `search`, `read_chunk` request/response contract |
| [CONTRACT_SOT.md](./CONTRACT_SOT.md) | Contract source of truth: Pydantic authoritative; MCP JSON Schema derived |
| [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md) | v0 entry/sink kinds, Go heuristics, suite vs product discovery rules |
| [STAGE_IR.md](./STAGE_IR.md) | v0 Parse/Extract/Resolve stage contracts and extract IR types |
| [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md) | Postgres 3NF product inventory schema sketch (`inventory` schema; H2-dual-store pitch) |
| [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md) | Neo4j structure store + Postgres `provenance` schema sketch (always-on multi-repo; H2-dual-store pitch) |

## Evaluation

| File | Description |
|------|-------------|
| [EVALUATION_SUITE.md](./EVALUATION_SUITE.md) | Suite design, scoring, process rules, templates |
| [EVALUATION_CASES.md](./EVALUATION_CASES.md) | Pinned R1–R3 cases + control (`suite_version` 0.2.1 ready-for-scoring; labeled vs product-proven matrix) |

## Planning and process

| File | Description |
|------|-------------|
| [SHAPEUP.md](./SHAPEUP.md) | Shape Up CLI, cycles, bets; plan lives in DB |

## Engineering ops

| File | Description |
|------|-------------|
| [CONFIGURATION.md](./CONFIGURATION.md) | `.env`-first configuration (Python, Docker) |
| [AGENT_NOTES.md](./AGENT_NOTES.md) | Conventions for agents: schema layout, 3NF, config, Shape Up |

## Live status (do not treat as SoT)

Narrative bullets below go stale. **Always** use:

```bash
uv run repomagic-shapeup next
uv run repomagic-shapeup status   # optional in-flight detail
```

- **Product docs:** Charter and architecture describe target system; [MVP.md](./MVP.md) defines current H1 wedge (P7–P10 path fidelity shipped).
- **Eval instrument:** [EVALUATION_CASES.md](./EVALUATION_CASES.md) (`suite_version` in that file). Structural scoring: `uv run repomagic-eval` — [P11_EVAL_HARNESS.md](./P11_EVAL_HARNESS.md). Dev improve loop: [DEV_HARNESS_LOOP.md](./DEV_HARNESS_LOOP.md).
- **Config:** `.env` at repo root; see [CONFIGURATION.md](./CONFIGURATION.md).
