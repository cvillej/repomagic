# Architecture

## Purpose

Define the system shape for a local MCP server that helps **LLM coding agents** explore and understand codebases: trustworthy inventory facts, structural path claims with explicit confidence, and live search—without pretending a single static graph is complete truth.

This document records architecture decisions. Tech choices inside each stage remain open until evaluation pressure demands them.

Related docs: `CHARTER.md`, `FAILURE_ANALYSIS.md`, `EVALUATION_SUITE.md`, `EVALUATION_CASES.md`, `MVP.md`.

---

## Current wedge (H1)

**P18 Java R4 path-fidelity closeout is shipped** (cycle `cycle-7-post-p7-backlog`, scopes 953–956). Spring create/login paths proven in-memory and via Neo4j on `r4-spring-slice`. See [MVP.md](./MVP.md) and [P18_PATH_FIDELITY.md](./P18_PATH_FIDELITY.md).

| Surface | Current status |
|---------|----------------|
| Postgres 3NF inventory | Shipped (P5 37, 40, 41) — [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md) |
| Graph + provenance | Shipped (P5 38, 39, 41, 45) — [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md) |
| Inventory MCP | Shipped (42; P13 837–839) — [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md), [P13_INVENTORY_GRAPH_EXTENSIONS.md](./P13_INVENTORY_GRAPH_EXTENSIONS.md) |
| Zoekt MCP | Shipped (43) — [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md) |
| Structure MCP (`path`, `callers`, `callees`) | Shipped (45); in-memory `GraphIndex` retained for eval/unit tests — [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md) |
| Operator ingest CLI | Shipped (59) — [INGEST_CLI.md](./INGEST_CLI.md), `uv run repomagic-ingest` |
| Dual-store path proof (R2 + control) | Shipped (60) — [`tests/test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py) |
| R3 chi-sqlx Create path proof | Shipped (75–77) — [`tests/test_mcp_path_tool.py`](../tests/test_mcp_path_tool.py), [`tests/test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py) |
| P9 R2 delete + R3 Get path proof | Shipped (93–97) — [P9_PATH_FIDELITY.md](./P9_PATH_FIDELITY.md) |
| P18 Java R4 create/login path proof | Shipped (953–956) — [P18_PATH_FIDELITY.md](./P18_PATH_FIDELITY.md) |
| Barium optional enrichment | Cut / optional later |

Dual-store ingest (`ingest_repo`) persists inventory + structure/provenance. Structure MCP reads Neo4j + Postgres provenance via [`src/repomagic/query/store.py`](../src/repomagic/query/store.py). P18 closes R4 Java HTTP→DB suite pressure on the Spring fixture slice. The wedge must still honor **D2** (confident vs hypothesis), **D7** (paths survive challenge), and **D8** (replaceable stages).

---

## Consumer model

The primary caller is an **LLM coding agent** (via MCP), not a human clicking a UI.

Consequences:

- Answers must separate **what we know** from **what we hypothesize**.
- The agent decides, given its task, what further evidence to gather (open a file, search, refine a path query).
- Responses should include locations (file + line), confidence/provenance on structural claims, and handles for next steps—not only narrative.

---

## Core decisions

| ID | Decision |
|----|----------|
| D1 | **Dual store:** persistent **graph** (structure / paths) **and** **Postgres 3NF** (inventory and factual metadata). |
| D2 | Structural and path answers label **confident evidence** vs **hypothesis**, with provenance where possible. |
| D3 | **Barium** (runtime tracing) is **optional**—a tool to improve accuracy when static/search evidence is weak; not required to index incomplete repos. |
| D4 | **Specialist multi-agent workers** are for the **evaluation / discovery harness only**, not product runtime MCP. |
| D5 | **Zoekt** is integral and **exposed via MCP** for real-time search by calling agents; also used in pipeline and eval. |
| D6 | **Postgres** is likewise a **first-class MCP surface** for 3NF-style questions (repo location, index time, languages, file/symbol locations, counts, etc.). |
| D7 | The product is **path and inventory answers that survive challenge**, not “the call graph as sole truth.” |
| D8 | Stages remain **replaceable** (charter pivot ethos): narrow contracts between ingest, parse, extract, resolve, stores, and MCP. |

---

## Center of gravity

```text
                    ┌── Zoekt (lexical / structural search) ──┐
                    │                                          │
 Source trees  ─────┼── Parse / Extract / Resolve ─────────────┼──► Graph store
                    │         (edges = claims + provenance)    │     (confident + hypothesis)
                    │                                          │
                    └── Ingest metadata / symbols ─────────────┴──► Postgres 3NF
                                                                       │
                    Optional: barium, external validators ─────────────┘
                                       │
                                       ▼
                          MCP server (agent-facing)
                          • inventory / relational tools (Postgres)
                          • search tools (Zoekt)
                          • structure / path tools (graph, with confidence)
                          • optional barium
```

**Facts** (high confidence, mostly deterministic ingest/extraction) live primarily in Postgres and in raw Zoekt hits.

**Structure claims** live in the graph, each with confidence tier and resolution method.

**Hypotheses** are weaker ranked possibilities (e.g. name-heuristic callees, semantic suggestions), never presented as equal to confident edges.

The calling LLM chooses what to trust and what to open next.

---

## Two stores, different jobs

### Postgres (3NF) — facts and inventory

Populated during pipeline ingestion (and updated on re-index / incremental update).

Intended contents (sketch — see [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md)):

- **Repos:** local path, remote URL if any, last indexed at, languages, file counts, optional generated summary (“what this repo solves”), index status/errors
- **Files:** path, language, hash, size, mtime
- **Symbols:** name, kind, file_id, start/end line, parent/container symbol if any
- **Imports / rough occurrences** (pre- or post-resolution as appropriate)
- **Index runs:** timestamps, versions of pipeline components, stats
- Optional: evaluation suite metadata for harness use

**Example agent questions (MCP over SQL facts)**

- Where is this repo on disk? When was it last indexed?
- How many files? What languages?
- Where is function `CreateTask`? File path and line number
- List files under `internal/handlers/`

These answers should be reliable and boring.

### Graph store — structure and paths

**Engine (H2):** Neo4j Community Edition — disk-backed, single database, `repo_id` partition for always-on multi-repo (design target ~1000 local repos). See [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md).

- **Nodes:** functions/methods, types, modules/packages, entry points, sinks (DB, config, external), etc.
- **Edges:** calls, imports, contains, entry-reaches, etc.
- **Every structural edge carries at least:**
  - confidence tier (e.g. `confident` | `hypothesis`) or numeric confidence
  - `method` (same-file AST, import-resolved, name-heuristic, barium-confirmed, validator-X, …)
  - optional links to evidence/provenance records

**Example agent questions**

- Callers / callees of X (optionally filtered by min confidence)
- Trace from HTTP handler E toward DB or config sinks; show path hops + confidence
- Unresolved or low-confidence call sites on a path

---

## Zoekt via MCP

Zoekt is not an internal implementation detail only.

- **Product:** MCP tools for live search over indexed trees so agents can locate definitions, strings, patterns, and then read chunks.
- **Pipeline / eval:** claim verification, sink mining, locating code for LLM inspection, harness agents finding symbols quickly.

Same principle for Postgres: agents query inventory through MCP rather than a hidden side channel.

---

## Optional barium (runtime)

- Invoked when accuracy is insufficient and a runnable target exists (tests, compose, known command).
- Traces attach as high-weight evidence (`method=barium` or equivalent).
- Never a prerequisite for indexing arbitrary incomplete checkouts.

---

## Specialist agents (harness only)

**P15 thin loop (shipped intent):** Cursor-native dev roles (Explorer → Querier → Evaluator → Supervisor) with typed JSON under `eval/harness/runs/`. See [DEV_HARNESS_LOOP.md](./DEV_HARNESS_LOOP.md). Supervisor **HITLs** Zoekt and inventory deficiencies before graph fixes.

Still deferred (not P15):

- Entry finder, sink finder, path critic, automated Labeler agent
- LLM auto-patch of Extract/Resolve

They consume the same MCP surfaces (Zoekt, Postgres, graph) where practical. They are **not** required at product runtime; product MCP stays tool-oriented with explicit confidence.

---

## Evidence vs hypothesis (response contract)

MCP structure/path tools should make the distinction unmistakable, for example:

- **Confident:** same-file resolved call; import-qualified resolution; barium-confirmed edge; deterministic symbol location in Postgres
- **Hypothesis:** name-only match across files; embedding neighbor; LLM-suggested hop without structural support

Agents should be able to request “confident only” or “include hypotheses.”

Inventory tools (Postgres) default to facts; any generated field (e.g. repo summary) must be labeled as generated.

---

## Stage boundaries (replaceable)

Logical stages (implementations swappable behind contracts):

1. **Ingest** — source trees + write Postgres inventory  
2. **Parse** — ASTs (e.g. tree-sitter)  
3. **Extract** — language-agnostic IR (symbols, call sites, imports, candidate entries/sinks)  
4. **Resolve** — multi-pass edges with confidence + method  
5. **Store** — graph persistence; Postgres already fed at ingest/extract as appropriate  
6. **Query** — path/reachability and graph read APIs  
7. **MCP** — inventory + search + structure tool families  
8. **Search (peer)** — Zoekt index build/update and query  

Downstream stages must not depend on concrete parser or search-engine types leaking across boundaries.

---

## Non-goals (architecture level)

- Perfect soundness on dynamic languages  
- Requiring full project build or language servers for every repo  
- Product-time multi-agent orchestration as the default answer path  
- Presenting heuristic edges as equal to verified facts  

---

## Open architecture slices (next docs)

Shaped during **cycle-2-tracer-shaping** (P3 scopes) before build:

- ~~MCP tool families and response shapes (confidence fields) (P3 scope 16)~~ → [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md) (v0 `path`, `callers`, `callees`)  
- ~~Entry/sink discovery model (heuristics + suite labels) (P3 scope 17)~~ → [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md)  
- ~~Stage interface contracts (IR sketch) (P3 scope 22)~~ → [STAGE_IR.md](./STAGE_IR.md) (v0 Parse/Extract/Resolve contracts + extract IR types)  
- ~~Parse/Extract/Resolve stub interfaces (P3 scope 23)~~ → [`src/repomagic/stages/`](../src/repomagic/stages/) (Python protocols + stubs)  
- ~~Same-file parse/extract/resolve (P3 scope 18)~~ → [`src/repomagic/stages/go/`](../src/repomagic/stages/go/) (tree-sitter Go; control fixture green in tests)  
- ~~Import-aware cross-package resolve (P3 scope 19)~~ → [`src/repomagic/stages/go/`](../src/repomagic/stages/go/) (strict import-aware; interface hops honest unresolved; tests in [`tests/test_cross_package_edges.py`](../tests/test_cross_package_edges.py), [`tests/test_r2_import_edges.py`](../tests/test_r2_import_edges.py))  
- ~~Entry/sink labeling on real repos (P3 scope 20)~~ → [`src/repomagic/stages/go/labels.py`](../src/repomagic/stages/go/labels.py) (OpenAPI/Chi entry + sqlc/sql_exec DB sinks; fixtures [`eval/fixtures/r2-slice/`](../eval/fixtures/r2-slice/), [`eval/fixtures/chi-sqlx-slice/`](../eval/fixtures/chi-sqlx-slice/); tests [`tests/test_r2_entry_sink_labels.py`](../tests/test_r2_entry_sink_labels.py), [`tests/test_chi_sqlx_labels.py`](../tests/test_chi_sqlx_labels.py))  
- ~~MCP path tool (P3 scope 21)~~ → [`src/repomagic/query/`](../src/repomagic/query/) + [`src/repomagic/mcp/server.py`](../src/repomagic/mcp/server.py) (in-memory graph query; stdio MCP `path`/`callers`/`callees`; confident vs hypothesis filtering; control hit+clean; R2 honest partial in [`tests/test_mcp_path_tool.py`](../tests/test_mcp_path_tool.py))  
- ~~Thin constructor wiring for interface fields (P3 scope 24)~~ → [`src/repomagic/stages/go/wiring.py`](../src/repomagic/stages/go/wiring.py) (`FieldBinding` on `ExtractBundle`; `New*` + cmd wiring; R2 wired create path in [`tests/test_r2_import_edges.py`](../tests/test_r2_import_edges.py), [`tests/test_mcp_path_tool.py`](../tests/test_mcp_path_tool.py))  
- ~~Hypothesis `name_heuristic` edges (P3 scope 25)~~ → [`src/repomagic/stages/go/resolve.py`](../src/repomagic/stages/go/resolve.py) (name-only fallback after structural resolve fails; never confident; unwired interface calls stay in `unresolved`; MCP filter via `include_hypotheses`; R2 elasticsearch stub in [`eval/fixtures/r2-slice/`](../eval/fixtures/r2-slice/); tests in [`tests/test_r2_import_edges.py`](../tests/test_r2_import_edges.py), [`tests/test_mcp_path_tool.py`](../tests/test_mcp_path_tool.py))  
- ~~Evidence/provenance fields on graph claims~~ → [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md) (H2 scope 33: Neo4j structure + Postgres `provenance`; v0 IR stub in [STAGE_IR.md](./STAGE_IR.md))  

Shaped during **cycle-3-dual-store** (H2-dual-store pitch):

- ~~Postgres 3NF product inventory schema sketch~~ → [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md) (H2 scope 32: `inventory` schema sketch + [`schema/inventory/`](../schema/inventory/))  
- ~~Graph store + provenance schema sketch~~ → [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md) (H2 scope 33: Neo4j CE structure store + Postgres `provenance` schema + [`schema/graph/`](../schema/graph/), [`schema/provenance/`](../schema/provenance/))  
- ~~Inventory MCP tool contract sketch~~ → [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) (H2 scope 34: `repo_info`, `list_files`, `find_symbol`; Pydantic models in [`src/repomagic/mcp/inventory_contract.py`](../src/repomagic/mcp/inventory_contract.py))  
- ~~Zoekt MCP tool contract sketch~~ → [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md) (H2 scope 35: `search`, `read_chunk`; Pydantic models in [`src/repomagic/mcp/zoekt_contract.py`](../src/repomagic/mcp/zoekt_contract.py))  
- ~~H2 wedge docs alignment~~ → [MVP.md](./MVP.md) § Current wedge; this doc § Current wedge (H2 scope 36)

Deferred to **later bets**:

- ~~Production Zoekt deploy (hardening)~~ → [P12_ZOEKT_HARDENING.md](./P12_ZOEKT_HARDENING.md) (operator path + HITL error codes)
- ~~Config-sink pack~~ → [P10_PATH_FIDELITY.md](./P10_PATH_FIDELITY.md) (P10 scopes 100–112)
- ~~Eval harness local suite runner~~ → [P11_EVAL_HARNESS.md](./P11_EVAL_HARNESS.md) (`uv run repomagic-eval`)
- ~~Dev harness improve loop (Cursor roles + HITL)~~ → [DEV_HARNESS_LOOP.md](./DEV_HARNESS_LOOP.md) (`uv run repomagic-harness`)
- Eval harness specialist fleet / automated Labeler at scale
- ~~Incremental Zoekt indexing~~ → [P16_INCREMENTAL_ZOEKT.md](./P16_INCREMENTAL_ZOEKT.md) (cheap reindex + skip-if-unchanged); ~~cross-repo search~~ → [P17_ZOEKT_CROSS_REPO.md](./P17_ZOEKT_CROSS_REPO.md) (multi-repo `repos=` + `SearchHit.repo`); ~~commit-aware~~ → [P20_ZOEKT_COMMIT_AWARE.md](./P20_ZOEKT_COMMIT_AWARE.md)
- ~~Optional barium attachment model~~ — **killed** (H3-barium); see [DELIVERY_AND_GAPS.md](./DELIVERY_AND_GAPS.md)
- ~~R3 Get/Read path if cut from P7 appetite~~ → P9
- ~~R2 delete path cases~~ → P9

Shaped on **cycle-5-product-proof** (P6 pitch):

- ~~Operator ingest CLI contract~~ → [INGEST_CLI.md](./INGEST_CLI.md) (P6 scope 59; `uv run repomagic-ingest`)
- ~~Dual-store path proof (R2 + control)~~ → [`tests/test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py) (P6 scope 60)

Shaped on **cycle-6-r3-path-fidelity** (P7 pitch):

- ~~R3 path fidelity contract~~ → [R3_PATH_FIDELITY.md](./R3_PATH_FIDELITY.md) (P7 scope 75; layered chi-sqlx fixture)
- ~~In-memory R3 Create path proof~~ → [`tests/test_mcp_path_tool.py`](../tests/test_mcp_path_tool.py) `test_chi_create_path_hit_clean` (P7 scope 76)
- ~~Neo4j R3 Create path proof~~ → [`tests/test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py) `test_store_chi_create_path_hit_clean` (P7 scope 77)

Shaped on **cycle-7-post-p7-backlog** (P9 pitch):

- ~~P9 path fidelity contract~~ → [P9_PATH_FIDELITY.md](./P9_PATH_FIDELITY.md)
- ~~R2 delete in-memory + Neo4j~~ → [`test_r2_wired_delete_path_hit_clean`](../tests/test_mcp_path_tool.py), [`test_store_r2_wired_delete_path_hit_clean`](../tests/test_mcp_structure_store.py)
- ~~R3 Get in-memory + Neo4j~~ → [`test_chi_get_path_hit_clean`](../tests/test_mcp_path_tool.py), [`test_store_chi_get_path_hit_clean`](../tests/test_mcp_structure_store.py)

Shaped on **cycle-7-post-p7-backlog** (P10 pitch):

- ~~P10 path fidelity contract~~ → [P10_PATH_FIDELITY.md](./P10_PATH_FIDELITY.md)
- ~~R1/R2 config in-memory + Neo4j~~ → [`test_r1_config_path_hit_clean`](../tests/test_r1_fastapi_labels.py), [`test_r2_config_path_hit_clean`](../tests/test_mcp_path_tool.py), store twins in [`test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py)

Shaped on **cycle-7-post-p7-backlog** (P11 pitch):

- ~~P11 eval harness contract~~ → [P11_EVAL_HARNESS.md](./P11_EVAL_HARNESS.md)
- ~~Local suite runner~~ → [`src/repomagic/eval/`](../src/repomagic/eval/), [`eval/suite.yaml`](../eval/suite.yaml), `uv run repomagic-eval`

Shaped on **cycle-7-post-p7-backlog** (P15 pitch):

- ~~Dev harness loop contract~~ → [DEV_HARNESS_LOOP.md](./DEV_HARNESS_LOOP.md)
- ~~Harness artifacts + repomagic-harness~~ → [`src/repomagic/harness/`](../src/repomagic/harness/), [`eval/harness/examples/`](../eval/harness/examples/)

Shaped on **cycle-7-post-p7-backlog** (P18 pitch):

- ~~Java parse/extract/resolve pipeline~~ → [`src/repomagic/stages/java/`](../src/repomagic/stages/java/) (tree-sitter-java; scopes 953–955)
- ~~Spring entry/sink heuristics~~ → [`src/repomagic/stages/java/labels.py`](../src/repomagic/stages/java/labels.py); tests [`tests/test_spring_entry_sink_labels.py`](../tests/test_spring_entry_sink_labels.py)
- ~~Spring constructor FieldBinding wiring~~ → [`src/repomagic/stages/java/wiring.py`](../src/repomagic/stages/java/wiring.py) (scope 956)
- ~~R4 path fidelity contract~~ → [P18_PATH_FIDELITY.md](./P18_PATH_FIDELITY.md)
- ~~In-memory R4 create/login path proof~~ → [`test_r4_create_path_hit_clean`](../tests/test_mcp_path_tool.py), [`test_r4_login_path_hit_clean`](../tests/test_mcp_path_tool.py)
- ~~Neo4j R4 create/login path proof~~ → [`test_store_r4_create_path_hit_clean`](../tests/test_mcp_structure_store.py), [`test_store_r4_login_path_hit_clean`](../tests/test_mcp_structure_store.py)

Shaped on **cycle-7-post-p7-backlog** (P12 pitch):

- ~~Zoekt operator hardening~~ → [P12_ZOEKT_HARDENING.md](./P12_ZOEKT_HARDENING.md) (runbook, `error` codes on `search`/`read_chunk`)
- ~~Incremental Zoekt indexing~~ → [P16_INCREMENTAL_ZOEKT.md](./P16_INCREMENTAL_ZOEKT.md) ([`src/repomagic/zoekt/index.py`](../src/repomagic/zoekt/index.py); proof [`tests/test_zoekt_incremental_proof.py`](../tests/test_zoekt_incremental_proof.py))
- ~~Cross-repo Zoekt search~~ → [P17_ZOEKT_CROSS_REPO.md](./P17_ZOEKT_CROSS_REPO.md) (proof [`tests/test_zoekt_cross_repo_proof.py`](../tests/test_zoekt_cross_repo_proof.py))
- ~~P20 commit-aware search~~ → [P20_ZOEKT_COMMIT_AWARE.md](./P20_ZOEKT_COMMIT_AWARE.md) (shipped)

Shaped on **cycle-7-post-p7-backlog** (P16 pitch):

- ~~Cheap reindex design note~~ → [P16_INCREMENTAL_ZOEKT.md](./P16_INCREMENTAL_ZOEKT.md) (scope 845)
- ~~Fingerprint + skip-if-unchanged in indexer~~ → [`src/repomagic/zoekt/index.py`](../src/repomagic/zoekt/index.py), [`src/repomagic/ingest/cli.py`](../src/repomagic/ingest/cli.py) (scope 846)
- ~~Live two-repo incremental proof~~ → [`tests/test_zoekt_incremental_proof.py`](../tests/test_zoekt_incremental_proof.py) (scope 847)
- ~~Docs closeout~~ → INGEST / ZOEKT / ARCHITECTURE pointers (scope 848)

Shaped on **cycle-7-post-p7-backlog** (P13 pitch):

- ~~Inventory/graph MCP extensions~~ → [P13_INVENTORY_GRAPH_EXTENSIONS.md](./P13_INVENTORY_GRAPH_EXTENSIONS.md) (`list_imports`, `list_index_runs`; graph edges/GDS cut)

---

## Changelog

### 0.1.26

- P16: incremental Zoekt indexing shipped — cheap per-repo reindex + skip-if-unchanged; [P16_INCREMENTAL_ZOEKT.md](./P16_INCREMENTAL_ZOEKT.md), proof [`tests/test_zoekt_incremental_proof.py`](../tests/test_zoekt_incremental_proof.py).
- P17: cross-repo Zoekt search shipped — multi-repo `repos=` + `SearchHit.repo`; [P17_ZOEKT_CROSS_REPO.md](./P17_ZOEKT_CROSS_REPO.md), proof [`tests/test_zoekt_cross_repo_proof.py`](../tests/test_zoekt_cross_repo_proof.py).
- P20: commit-aware Zoekt search shipped — optional `revision` on search/read, git-backed indexer + `read_chunk`; [P20_ZOEKT_COMMIT_AWARE.md](./P20_ZOEKT_COMMIT_AWARE.md), proof [`tests/test_zoekt_commit_aware_proof.py`](../tests/test_zoekt_commit_aware_proof.py).

### 0.1.25

- P13: inventory MCP extensions — `list_imports`, `list_index_runs` shipped; [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md), [P13_INVENTORY_GRAPH_EXTENSIONS.md](./P13_INVENTORY_GRAPH_EXTENSIONS.md); graph/GDS/JSON Schema cuts recorded.

### 0.1.24

- P15: dev harness loop — Cursor roles, typed artifacts, supervisor HITL for Zoekt/inventory; Labeler agent cut.

### 0.1.23

- P11: local eval harness — `repomagic-eval` scores 9 ready-for-scoring cases on product fixtures; specialist agent fleet cut.

### 0.1.22

- P10 scope 111: suite matrix + deferred lists — R1 Settings and R2 config→DB open marked shipped. See [P10_PATH_FIDELITY.md](./P10_PATH_FIDELITY.md), [EVALUATION_CASES.md](./EVALUATION_CASES.md).

### 0.1.21

- P9 scope 98: suite matrix + deferred lists — R2 delete and R3 Get marked shipped; config-sink remains deferred (**P10**). See [P9_PATH_FIDELITY.md](./P9_PATH_FIDELITY.md), [EVALUATION_CASES.md](./EVALUATION_CASES.md).

### 0.1.20

- P6 scope 59: Operator ingest CLI — [`src/repomagic/ingest/cli.py`](../src/repomagic/ingest/cli.py) (`uv run repomagic-ingest`); checkout-relative source paths in [`src/repomagic/repos/collect.py`](../src/repomagic/repos/collect.py).
- P6 scope 60: Dual-store R2 + control path proof — [`tests/test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py); dedupe unresolved writes in [`src/repomagic/graph/writers.py`](../src/repomagic/graph/writers.py).

### 0.1.19

- P6 shaping: dual-store product proof pitch scoped on `cycle-5-product-proof`; [INGEST_CLI.md](./INGEST_CLI.md) contract + path-proof test plan; [MVP.md](./MVP.md) and this doc § Current wedge updated; P5 shipped; P4 deferred language removed; R3 full path cut from P6 appetite.

### 0.1.18

- P5 scope 44: Docs wedge build status — [MVP.md](./MVP.md), this doc § Current wedge, [CHARTER.md](./CHARTER.md) now reflect P5 build complete; scopes 42–43 were already shipped and are now documented.

### 0.1.17

- P5 scope 45: Neo4j-backed structure MCP cutover — [`src/repomagic/query/store.py`](../src/repomagic/query/store.py), [`src/repomagic/graph/queries.py`](../src/repomagic/graph/queries.py); MCP handlers query ingested dual store; tests in [`tests/test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py).

### 0.1.16

- P5 build alignment: scopes 37–40 shipped (models + writers, test-only); remaining order locked — ingest orchestration (41) → Neo4j structure MCP cutover (45) → live inventory/Zoekt handlers (42–43) → docs wedge (44). [MVP.md](./MVP.md) and this doc § Current wedge updated.

### 0.1.15

- H2 scope 36: H2 wedge docs alignment — [MVP.md](./MVP.md) and this doc § Current wedge (H1) now reflect dual-store as current wedge; barium cut; build (writers/handlers/deploy) deferred.

### 0.1.14

- H2 scope 35: Zoekt MCP tool contract sketch — [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md) (`search`, `read_chunk`; Pydantic models at [`src/repomagic/mcp/zoekt_contract.py`](../src/repomagic/mcp/zoekt_contract.py)).

### 0.1.13

- H2 scope 34: Inventory MCP tool contract sketch — [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) (`repo_info`, `list_files`, `find_symbol`; Pydantic models at [`src/repomagic/mcp/inventory_contract.py`](../src/repomagic/mcp/inventory_contract.py)).

### 0.1.12

- H2 scope 33: Graph store + provenance schema sketch — [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md) (Neo4j CE always-on multi-repo structure store; Postgres `provenance.evidence` / `unresolved`; reference artifacts at [`schema/graph/`](../schema/graph/), [`schema/provenance/`](../schema/provenance/); Neo4j in [`docker/compose.yml`](../docker/compose.yml)).

### 0.1.11

- H2 scope 32: Postgres 3NF product inventory schema sketch — [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md) (`inventory.repo`, `index_run`, `file`, `symbol`, `import_decl`; reference DDL at [`schema/inventory/`](../schema/inventory/)).

### 0.1.10

- P3 scope 25: hypothesis `name_heuristic` edges in [`src/repomagic/stages/go/resolve.py`](../src/repomagic/stages/go/resolve.py); name-only fallback emits `confidence: hypothesis` without upgrading to confident; unwired interface calls remain in `unresolved`; elasticsearch name-collision stub in [`eval/fixtures/r2-slice/internal/elasticsearch/`](../eval/fixtures/r2-slice/internal/elasticsearch/); tests in [`tests/test_r2_import_edges.py`](../tests/test_r2_import_edges.py), [`tests/test_mcp_path_tool.py`](../tests/test_mcp_path_tool.py).

### 0.1.9

- P3 scope 24: thin constructor wiring for interface fields — [`src/repomagic/stages/go/wiring.py`](../src/repomagic/stages/go/wiring.py) emits `field_bindings` on `ExtractBundle`; resolve uses bindings for confident interface-field hops; extended [`eval/fixtures/r2-slice/`](../eval/fixtures/r2-slice/) with `internal/service/task.go` + `cmd/rest-server/main.go`; tests in [`tests/test_r2_import_edges.py`](../tests/test_r2_import_edges.py), [`tests/test_mcp_path_tool.py`](../tests/test_mcp_path_tool.py).

### 0.1.8

- P3 scope 21: MCP structure tools — in-memory query at [`src/repomagic/query/`](../src/repomagic/query/) and stdio server at [`src/repomagic/mcp/server.py`](../src/repomagic/mcp/server.py) (`uv run repomagic-mcp`); `path`/`callers`/`callees` with confident vs hypothesis filtering; tests in [`tests/test_mcp_path_tool.py`](../tests/test_mcp_path_tool.py).

### 0.1.7

- P3 scope 20: Go Extract entry/DB sink labels in [`src/repomagic/stages/go/labels.py`](../src/repomagic/stages/go/labels.py) (`openapi_server_interface`, `chi_route_method`, `generated_query_func`, `sql_exec_method`); R2 + Chi mini fixtures; config sinks cut for this scope.

### 0.1.6

- P3 scope 19: strict import-aware cross-package resolve in Python [`src/repomagic/stages/go/`](../src/repomagic/stages/go/) (`GoResolver`, imports/methods/selectors extract); fixtures [`eval/fixtures/cross-package-chain/`](../eval/fixtures/cross-package-chain/), [`eval/fixtures/r2-slice/`](../eval/fixtures/r2-slice/).

### 0.1.5

- P3 scope 18: same-file control green — real Go parse/extract/same-file resolve at [`src/repomagic/stages/go/`](../src/repomagic/stages/go/); `ctrl-same-file-chain` exercised in [`tests/test_same_file_control.py`](../tests/test_same_file_control.py).

### 0.1.4

- Linked [STAGE_IR.md](./STAGE_IR.md) for v0 stage contracts and extract IR types (P3 scope 22)

### 0.1.3

- Linked [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md) for v0 entry/sink discovery model (P3 scope 17)

### 0.1.2

- Linked [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md) for v0 structure tool I/O (P3 scope 16)

### 0.1.1

- Added **Current wedge (v0)** section; linked MVP.md; reordered open slices by phase

### 0.1.0

- Initial architecture from design discussion: dual store, agent consumer, confidence vs hypothesis, Zoekt + Postgres MCP, optional barium, harness-only specialist agents, replaceable stages
