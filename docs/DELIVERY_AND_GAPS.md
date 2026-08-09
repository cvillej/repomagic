# Delivery and gap inventory

Engineering inventory of what Repomagic has **delivered** versus **gaps**, with related files and leftover work. Includes defects, stale docs, and improvement opportunities noticed during review (2026-08-09).

This document is **not** the Shape Up plan. Project planning SoT remains Postgres `shapeup` (`uv run repomagic-shapeup next`). Do not treat the gap list below as an ordered bet queue.

## Shape Up crosswalk (evidence → pitch)

Post-P7 backlog is inventoried in Shape Up on cycle `cycle-7-post-p7-backlog` (linear deps: P8→P9→…→P14). This table links gap IDs to pitches only; order and status come from `next`, not from this file.

| Gap / finding | Pitch | Horizon |
|---------------|-------|---------|
| Stale/contradictory docs; suite labeled vs product-proven; `test_seed_and_status` | **P8** Docs + Shape Up hygiene | H1 |
| **G12** Stub\* public exports (optional cleanup) | **P8** (scope) | H1 |
| **G2** R3 Get/Read; **G3** R2 delete; **G13** deepen as needed | **P9** R1–R3 remaining HTTP→DB paths | H1 |
| **G1** config-sink; **G4** `r2-config-db-open`; **G5** `r1-config-settings`; **G6** under suite pressure | **P10** Config-sink pack | H1 |
| **G7** eval harness / suite scoring | **P11** Eval harness / suite scoring | H1 |
| **G9** Zoekt production hardening & scale | **P12** Zoekt production hardening and scale | H1 |
| **G11** inventory / graph contract extensions | **P13** Inventory / graph contract extensions | H1 |
| **G8** R4 / R5 / name-collision | **P14** R4 / R5 / name-collision suite | H1 |
| **G10** barium (optional) | **H3-barium** | H3 (promote to H1 when wanted in `next`) |

## Method

Evidence sources (cross-checked):

| Layer | Sources |
|-------|---------|
| Claims | [MVP.md](./MVP.md), [ARCHITECTURE.md](./ARCHITECTURE.md), [CHARTER.md](./CHARTER.md), contract docs, [R3_PATH_FIDELITY.md](./R3_PATH_FIDELITY.md), [EVALUATION_CASES.md](./EVALUATION_CASES.md) |
| Code | [`src/repomagic/`](../src/repomagic/) |
| Proof | [`tests/`](../tests/), [`eval/fixtures/`](../eval/fixtures/) |
| Schemas | [`schema/`](../schema/) |

Status labels used below:

| Label | Meaning |
|-------|---------|
| **Shipped** | Code + automated tests (or schema artifacts) match the claim |
| **Partial** | Some proof exists; suite case or full contract not closed |
| **Gap** | Documented intent or suite case without product proof |
| **Cut / deferred** | Explicitly out of current wedge appetite |

**Excluded from follow-up in this inventory:** Shape Up process hygiene (idle `next`, cycle/bet bookkeeping). Those are planning concerns, not product delivery gaps.

---

## Delivered inventory (by surface)

### Go path tracer

**Status:** Shipped for HTTP→DB Create paths on control, R2 wired create, and R3 chi-sqlx Create.

| Piece | Files | Proving tests |
|-------|-------|---------------|
| Parse / extract / resolve / pipeline | [`src/repomagic/stages/go/`](../src/repomagic/stages/go/) (`parse.py`, `extract.py`, `resolve.py`, `pipeline.py`, `packages.py`, `ast_store.py`) | [`tests/test_same_file_control.py`](../tests/test_same_file_control.py), [`tests/test_cross_package_edges.py`](../tests/test_cross_package_edges.py), [`tests/test_r2_import_edges.py`](../tests/test_r2_import_edges.py) |
| Entry + DB sink labels | [`src/repomagic/stages/go/labels.py`](../src/repomagic/stages/go/labels.py) | [`tests/test_r2_entry_sink_labels.py`](../tests/test_r2_entry_sink_labels.py), [`tests/test_chi_sqlx_labels.py`](../tests/test_chi_sqlx_labels.py) |
| Constructor field wiring | [`src/repomagic/stages/go/wiring.py`](../src/repomagic/stages/go/wiring.py) | R2 wired path tests in [`tests/test_r2_import_edges.py`](../tests/test_r2_import_edges.py), [`tests/test_mcp_path_tool.py`](../tests/test_mcp_path_tool.py) |
| Stage IR + protocols | [`src/repomagic/stages/ir.py`](../src/repomagic/stages/ir.py), [STAGE_IR.md](./STAGE_IR.md) | [`tests/test_stages_ir.py`](../tests/test_stages_ir.py) |

**Go entry heuristics present:** `openapi_server_interface`, `chi_route_method`, `http_handle_func`, `mux_route_method`, `function_entry_by_name` (hypothesis).

**Go DB sink heuristics present:** `generated_query_func`, `sql_exec_method`, `db_sink_by_name` (hypothesis).

### Python FastAPI pack

**Status:** Shipped for R1 login + create on fixture slice (not full pinned FastAPI template).

| Piece | Files | Proving tests |
|-------|-------|---------------|
| Python stages | [`src/repomagic/stages/python/`](../src/repomagic/stages/python/) | [`tests/test_r1_fastapi_labels.py`](../tests/test_r1_fastapi_labels.py) |
| Fixture | [`eval/fixtures/r1-fastapi-slice/`](../eval/fixtures/r1-fastapi-slice/) | Same |

**Heuristics present:** `fastapi_api_route_decorator`; sinks `sqlmodel_session_write`, `sqlmodel_session_exec`; hypothesis `repository_method_name`.

### Structure MCP (`path`, `callers`, `callees`)

**Status:** Shipped — in-memory for eval/unit tests; Neo4j + Postgres provenance for store path after ingest.

| Piece | Files | Proving tests |
|-------|-------|---------------|
| MCP server + contract | [`src/repomagic/mcp/server.py`](../src/repomagic/mcp/server.py), [`src/repomagic/mcp/contract.py`](../src/repomagic/mcp/contract.py), [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md) | [`tests/test_mcp_contract.py`](../tests/test_mcp_contract.py) |
| In-memory query | [`src/repomagic/query/path.py`](../src/repomagic/query/path.py), [`query/neighbors.py`](../src/repomagic/query/neighbors.py), [`query/graph.py`](../src/repomagic/query/graph.py) | [`tests/test_mcp_path_tool.py`](../tests/test_mcp_path_tool.py) |
| Store-backed query | [`src/repomagic/query/store.py`](../src/repomagic/query/store.py) | [`tests/test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py) |

**Hit+clean proofs:**

| Path | In-memory | Neo4j after ingest |
|------|-----------|--------------------|
| Control same-file | `test_control_path_hit_clean` | `test_store_path_hit_clean` |
| R2 Create→InsertTask (wired) | `test_r2_wired_create_path_hit_clean` | `test_store_r2_wired_create_path_hit_clean` |
| Chi Create→sqlx InsertBook | `test_chi_create_path_hit_clean` | `test_store_chi_create_path_hit_clean` |

Also: honest partial for unwired R2 create; hypothesis filter; callers/callees on control.

### Inventory MCP

**Status:** Shipped for `repo_info`, `list_files`, `find_symbol`.

| Piece | Files | Proving tests |
|-------|-------|---------------|
| Models / writers / queries | [`src/repomagic/inventory/`](../src/repomagic/inventory/) | [`tests/test_inventory_models.py`](../tests/test_inventory_models.py), [`tests/test_inventory_writers.py`](../tests/test_inventory_writers.py) |
| Contract + handlers | [`src/repomagic/mcp/inventory_contract.py`](../src/repomagic/mcp/inventory_contract.py), [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) | [`tests/test_inventory_mcp_contract.py`](../tests/test_inventory_mcp_contract.py), [`tests/test_mcp_inventory.py`](../tests/test_mcp_inventory.py) |
| Schema sketch | [`schema/inventory/`](../schema/inventory/), [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md) | Writer/model tests |

### Zoekt MCP

**Status:** Shipped for local deploy + `search` / `read_chunk` handlers (not production hardening).

| Piece | Files | Proving tests |
|-------|-------|---------------|
| Client / index / queries | [`src/repomagic/zoekt/`](../src/repomagic/zoekt/) | [`tests/test_mcp_zoekt.py`](../tests/test_mcp_zoekt.py) |
| Contract | [`src/repomagic/mcp/zoekt_contract.py`](../src/repomagic/mcp/zoekt_contract.py), [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md) | [`tests/test_zoekt_mcp_contract.py`](../tests/test_zoekt_mcp_contract.py) |

### Dual-store ingest + CLI

**Status:** Shipped.

| Piece | Files | Proving tests |
|-------|-------|---------------|
| Orchestration | [`src/repomagic/ingest/orchestrate.py`](../src/repomagic/ingest/orchestrate.py) | [`tests/test_dual_store_ingest.py`](../tests/test_dual_store_ingest.py) |
| CLI (`uv run repomagic-ingest`) | [`src/repomagic/ingest/cli.py`](../src/repomagic/ingest/cli.py), [INGEST_CLI.md](./INGEST_CLI.md) | [`tests/test_ingest_cli.py`](../tests/test_ingest_cli.py) |
| Graph writers + provenance | [`src/repomagic/graph/`](../src/repomagic/graph/), [`src/repomagic/provenance/`](../src/repomagic/provenance/), [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md) | [`tests/test_graph_writers.py`](../tests/test_graph_writers.py), [`tests/test_provenance_models.py`](../tests/test_provenance_models.py) |

### Eval instrument (labels only)

**Status:** Shipped as **hand-labeled suite** (`suite_version` 0.2.0 ready-for-scoring). Not an automated scorer.

| Piece | Files |
|-------|-------|
| Suite design | [EVALUATION_SUITE.md](./EVALUATION_SUITE.md) |
| Cases | [EVALUATION_CASES.md](./EVALUATION_CASES.md) |
| Fixtures | [`eval/fixtures/same-file-chain/`](../eval/fixtures/same-file-chain/), [`r2-slice/`](../eval/fixtures/r2-slice/), [`chi-sqlx-slice/`](../eval/fixtures/chi-sqlx-slice/), [`r1-fastapi-slice/`](../eval/fixtures/r1-fastapi-slice/), [`cross-package-chain/`](../eval/fixtures/cross-package-chain/) |

---

## Gaps (with related files and leftover work)

### G1 — Config-sink pack

| | |
|--|--|
| **Status** | Gap (cut from P3/P7; candidate later pitch) |
| **Docs** | [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md) § Go v0 sink heuristics — `config`; [MVP.md](./MVP.md) deferred; [CHARTER.md](./CHARTER.md); [R3_PATH_FIDELITY.md](./R3_PATH_FIDELITY.md) cuts |
| **Code today** | `SinkKind.CONFIG` in [`src/repomagic/stages/ir.py`](../src/repomagic/stages/ir.py); MCP `toward: ["config"]` in [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md). **No** `os_getenv` / `env_config_get` / Settings labeling in [`go/labels.py`](../src/repomagic/stages/go/labels.py) or [`python/labels.py`](../src/repomagic/stages/python/labels.py) |
| **Leftover** | Implement config heuristics; deepen fixtures for `r2-config-db-open` and `r1-config-settings`; add label + path (+ optional Neo4j) proofs with `toward=["config"]` or config-terminal paths |

### G2 — R3 Get/Read path (`r3-http-book-get-store`)

| | |
|--|--|
| **Status** | Gap (explicitly cut from P7) |
| **Docs** | [EVALUATION_CASES.md](./EVALUATION_CASES.md) case; [R3_PATH_FIDELITY.md](./R3_PATH_FIDELITY.md) cut table |
| **Code / fixture** | [`eval/fixtures/chi-sqlx-slice/`](../eval/fixtures/chi-sqlx-slice/) has Create layering only — no `Handler.Get` / read usecase / `GetContext` |
| **Leftover** | Add Get/Read layers to chi-sqlx (or pin go8 slice); labels + in-memory + Neo4j path tests mirroring Create |

### G3 — R2 delete path (`r2-http-delete-task-db`)

| | |
|--|--|
| **Status** | Partial / gap — fixture code exists; no automated path proof |
| **Docs** | [EVALUATION_CASES.md](./EVALUATION_CASES.md); cut from P7 appetite in [ARCHITECTURE.md](./ARCHITECTURE.md) deferred list |
| **Fixture** | DeleteTask present in [`eval/fixtures/r2-slice/internal/rest/task_handler.go`](../eval/fixtures/r2-slice/internal/rest/task_handler.go), [`internal/postgresql/task.go`](../eval/fixtures/r2-slice/internal/postgresql/task.go), sqlc `DeleteTask` |
| **Leftover** | Wire delete path the same way as create (if needed); add `test_*_delete_*_hit_clean` in-memory + store tests; assert `must_not` vs InsertTask |

### G4 — R2 config→DB open (`r2-config-db-open`)

| | |
|--|--|
| **Status** | Gap — suite labeled; fixture incomplete |
| **Docs** | [EVALUATION_CASES.md](./EVALUATION_CASES.md) (`envvar.Load`, `Configuration.Get`, `NewPostgreSQL`, `pgxpool.New`) |
| **Fixture** | [`eval/fixtures/r2-slice/`](../eval/fixtures/r2-slice/) has `cmd/rest-server/main.go` but **no** `internal/envvar`, `cmd/internal/postgresql`, or config Get chain |
| **Leftover** | Slice in envvar + NewPostgreSQL files; implement `env_config_get` / `pgx_pool_open` (or equivalent); path proof from startup entry → config → pool open |

### G5 — R1 config settings (`r1-config-settings`)

| | |
|--|--|
| **Status** | Gap |
| **Docs** | [EVALUATION_CASES.md](./EVALUATION_CASES.md) |
| **Fixture** | [`eval/fixtures/r1-fastapi-slice/`](../eval/fixtures/r1-fastapi-slice/) has routes/security/crud/deps only — **no** `core/config.py` or `core/db.py` |
| **Leftover** | Add Settings + consumers to fixture; Python config heuristics; path/label proof |

### G6 — Documented DB heuristics not implemented

| Heuristic (docs) | Doc | Product code |
|------------------|-----|--------------|
| `sql_prepare_named` | [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md) | Absent from `go/labels.py` |
| `pgx_pool_open` | Same | Absent |
| `repository_method_name` (Go) | Same | Absent (Python has hypothesis variant) |
| `manual_suite_label` | Same | Harness-only; no harness |

**Leftover:** Either implement under suite pressure or mark docs as “planned / not product v0” so contracts match code.

### G7 — Automated eval harness / suite scoring

| | |
|--|--|
| **Status** | Gap (deferred; not required for P1 instrument) |
| **Docs** | [EVALUATION_SUITE.md](./EVALUATION_SUITE.md) agent protocol; [ARCHITECTURE.md](./ARCHITECTURE.md) “eval harness specialist agents at scale” |
| **Code** | No `src/repomagic/eval/` package; no runner that loads EVALUATION_CASES and scores MCP output |
| **Leftover** | Suite runner + reporting; optional specialist harness agents |

### G8 — R4 / R5 / name-collision

| | |
|--|--|
| **Status** | Cut / deferred (candidates only) |
| **Docs** | [EVALUATION_CASES.md](./EVALUATION_CASES.md) |
| **Leftover** | Pin repos, hand-label, fixtures, language/framework packs as needed |

### G9 — Production Zoekt hardening & scale

| | |
|--|--|
| **Status** | Deferred |
| **Docs** | [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md), [MVP.md](./MVP.md), [INGEST_CLI.md](./INGEST_CLI.md) |
| **Leftover** | Production deploy hardening; cross-repo / commit-aware search; incremental / ~1000-repo operator scale |

### G10 — Barium (optional runtime enrichment)

| | |
|--|--|
| **Status** | Cut / optional later |
| **Docs** | [ARCHITECTURE.md](./ARCHITECTURE.md) D3; MCP barium tools reserved in [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md) |
| **Leftover** | Attachment model + tools when suite pressure demands |

### G11 — Inventory / graph contract extensions

| Deferred tool / model | Doc |
|-----------------------|-----|
| `list_imports`, index-run history, eval metadata tools | [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) |
| `:IMPORTS` / `:CONTAINS` / `:ENTRY_REACHES`; GDS | [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md) |
| Eval suite metadata tables; barium enrichment | [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md) |
| Numeric confidence; JSON Schema files | [STAGE_IR.md](./STAGE_IR.md) |

### G12 — Stage stubs still exported

| | |
|--|--|
| **Status** | Intentional fail-closed placeholders (not a product path) |
| **Files** | [`src/repomagic/stages/stubs.py`](../src/repomagic/stages/stubs.py) (`NotImplementedError`); exported from [`stages/__init__.py`](../src/repomagic/stages/__init__.py) |
| **Tests** | `test_stubs_fail_closed` in [`tests/test_stages_ir.py`](../tests/test_stages_ir.py) |
| **Leftover** | Optional cleanup: stop exporting stubs from public package surface if they confuse consumers |

### G13 — Thin fixtures vs pinned suite SHAs

| | |
|--|--|
| **Status** | Partial by design |
| **Docs** | Suite pins full R1–R3 SHAs; product proofs use slices |
| **Risk** | Slice drift from labeled expected paths on full repos |
| **Leftover** | Occasional pin-walk smoke, or deepen slices toward suite expectations (Get, config, delete) |

---

## Eval coverage matrix (suite vs product proof)

| Case ID | Suite status | Fixture | Automated product proof |
|---------|--------------|---------|-------------------------|
| `ctrl-same-file-chain` | ready-for-scoring | `same-file-chain/` | Hit+clean memory + Neo4j |
| `r1-http-login-db` | ready-for-scoring | `r1-fastapi-slice/` (partial) | Labels + in-memory path |
| `r1-http-create-item-db` | ready-for-scoring | `r1-fastapi-slice/` (partial) | Labels + in-memory path |
| `r1-config-settings` | ready-for-scoring | **Missing** config/db files | **None** |
| `r2-http-create-task-db` | ready-for-scoring | `r2-slice/` (+ wiring) | Hit+clean memory + Neo4j |
| `r2-http-delete-task-db` | ready-for-scoring | Delete code in `r2-slice/` | **No dedicated tests** |
| `r2-config-db-open` | ready-for-scoring | **Missing** envvar/pg open | **None** |
| `r3-http-resource-store` | ready-for-scoring | `chi-sqlx-slice/` Create | Hit+clean memory + Neo4j (Create) |
| `r3-http-book-get-store` | ready-for-scoring | **No Get/Read** | **None** (cut P7) |
| `r4-*` / `r5-*` | candidates only | — | — |

---

## Defects and improvements noticed

### Bugs / failing tests

| Finding | Detail |
|---------|--------|
| `tests/test_shapeup.py::test_seed_and_status` **fails** | After `seed_repomagic_plan()`, `status().current_cycle` is `None` (all cycles closed / no active cycle). Assertion expects a current cycle. Observed in full suite: **152 passed, 1 failed**. Product MCP/tracer tests green. |

### Stale or contradictory docs

| Finding | Detail |
|---------|--------|
| [R3_PATH_FIDELITY.md](./R3_PATH_FIDELITY.md) body stale | Header says P7 shipped (scopes 75–77), but § Purpose/Problem still say “R3 remains **labels only**”, “no automated path tests”, “no Neo4j ingest proof”, and fixture “Today” table still describes 2-hop / usecase absent. Contradicts MVP and actual `test_chi_create_path_*` / `test_store_chi_create_path_*`. |
| [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md) ahead of code | Lists config sinks and several DB heuristics as Go v0 product heuristics; only a subset is implemented in `go/labels.py`. |
| [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md) easy to misread | Purpose says shipped; nearby “out of scope for this contract” language still mentions deploy/wiring as document-boundary, not “unbuilt”. |
| [STAGE_IR.md](./STAGE_IR.md) persistence framing | Some “persistence deferred” language while inventory/graph persistence is shipped elsewhere. |

### Improvements (non-blocking)

| Idea | Why |
|------|-----|
| Rewrite R3_PATH_FIDELITY to “Create shipped; Get cut” | Remove false “labels only” signal for agents |
| Align ENTRY_SINK tables with implemented heuristic IDs | Avoid false confidence that config/pgx heuristics exist |
| Add delete-path tests (low hanging) | Fixture already has DeleteTask → repo → sqlc |
| Clarify “ready-for-scoring” vs “product-proven” in EVALUATION_CASES | Suite labels ≠ automated MCP proof |
| Optional: retire or hide `Stub*` exports | Real pipelines never use them |

---

## Out of scope for this inventory’s follow-up

Do **not** treat these as deliverables of this document:

- Placing or shipping bets/cycles (use the Shape Up CLI)
- Implementing any gap above (this file only records them)

When prioritizing product work, use Shape Up (`uv run repomagic-shapeup next`); use this file as an **evidence map** and the crosswalk above for gap→pitch linkage.

---

## Related docs

- [MVP.md](./MVP.md) — current wedge narrative
- [ARCHITECTURE.md](./ARCHITECTURE.md) — system shape and deferred list
- [EVALUATION_CASES.md](./EVALUATION_CASES.md) — suite instrument
- [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md) — entry/sink model
- [R3_PATH_FIDELITY.md](./R3_PATH_FIDELITY.md) — R3 Create proof contract (needs stale-body refresh)
