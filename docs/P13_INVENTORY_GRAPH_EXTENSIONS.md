# Inventory / graph contract extensions (P13)

## Purpose

Shape pitch **P13** — ship a small-batch extension to the Postgres inventory MCP tool family under harness/operator pressure. This document is the **source of truth** for what moves from “Later” in [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md), [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md), and [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md) into this bet.

Related: [ARCHITECTURE.md](./ARCHITECTURE.md) § Postgres (3NF), [DEV_HARNESS_LOOP.md](./DEV_HARNESS_LOOP.md) (inventory HITL → P13), [STAGE_IR.md](./STAGE_IR.md), [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md).

Implementation scopes: **838** (models/tools), **839** (tests), **840** (docs closeout — merge extensions into INVENTORY_MCP_CONTRACT and update deferred pointers).

---

## Appetite (locked)

| In | Out |
|----|-----|
| MCP `list_imports` over existing `inventory.import_decl` | Neo4j GDS analytics |
| MCP `list_index_runs` over existing `inventory.index_run` | Formal JSON Schema files for every IR/MCP type |
| Contract types + worked examples aligned with v0 inventory MCP style | Eval suite metadata tables/tools |
| Pydantic models + query layer in scope **838** | Neo4j `:IMPORTS` / `:CONTAINS` / `:ENTRY_REACHES` |
| | Numeric confidence; barium (killed); R4/R5 pinning (**P18**/**P19**); Zoekt scale (**P12** shipped, **P16**/**P17** deferred) |

**Why this cut:** `ImportDecl` and `IndexRun` rows are already written by ingest ([`src/repomagic/inventory/writers.py`](../src/repomagic/inventory/writers.py)). Inventory HITL ([`DEV_HARNESS_LOOP.md`](./DEV_HARNESS_LOOP.md)) pressures Postgres/MCP facts, not new graph edge kinds. Reserved Neo4j edges and eval metadata need extract/schema work beyond `small_batch`; pitch rabbit holes name GDS and JSON Schema sprawl as cut targets.

---

## Tool family (P13 additions)

| Tool | Purpose |
|------|---------|
| `list_imports` | List import declarations from the last successful index run, optionally filtered by file path prefix |
| `list_index_runs` | List index-run history for a repo (audit, failed runs, re-index timeline) |

**Still out of scope:** structure tools (`path`, `callers`, `callees`); Zoekt MCP; barium; resolved import targets or call edges; graph traversal.

All P13 tools reuse shared types from [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md): `RepoRef`, path/line rules, `IndexStatus`. Results are **deterministic facts** from Postgres — no confidence tiers, resolution methods, or Neo4j joins.

---

## Shared types (P13)

### `ImportEntry`

One row from `inventory.import_decl` joined to `inventory.file.path`.

```json
{
  "file": "internal/handler/handler.go",
  "imported_path": "github.com/repomagic/eval/fixtures/cross-package-chain/internal/svc",
  "alias": null,
  "is_dot": false,
  "is_blank": false,
  "start_line": 4,
  "end_line": 4
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `file` | yes | Repo-relative path of the importing file |
| `imported_path` | yes | Import path string from extract (pre-resolution) |
| `alias` | no | Local alias when present |
| `is_dot` | yes | Dot import (Go `.`) |
| `is_blank` | yes | Blank identifier import (Go `_`) |
| `start_line` | yes | 1-based start line of the import declaration |
| `end_line` | no | 1-based end line (inclusive) when known |

**Semantics:** These are **extract facts**, not resolved module targets. Cross-package resolution belongs to structure tools and the graph store.

### `IndexRunEntry`

One row from `inventory.index_run`.

```json
{
  "id": 42,
  "status": "succeeded",
  "started_at": "2026-08-08T09:55:00Z",
  "finished_at": "2026-08-08T10:00:00Z",
  "error_message": null,
  "is_current": true
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `id` | yes | `inventory.index_run.id` |
| `status` | yes | `IndexStatus`: `running` \| `succeeded` \| `failed` |
| `started_at` | yes | Run start (ISO 8601) |
| `finished_at` | no | Run end; null while `status = running` |
| `error_message` | no | Populated when `status = failed`; omit or null on success |
| `is_current` | yes | `true` when `id` equals `repo.last_successful_index_run_id` |

**Optional in v0 implementation (may omit from MCP result):** `parse_version`, `extract_version`, `resolve_version`, `stats` — columns exist on the table but are operator/debug detail; scope **838** may expose them only if trivial. Contract minimum is the table above.

---

## Tool: `list_imports`

Answer factual questions about import declarations in an indexed repo: *What does `handler.go` import? List imports under `internal/`.*

Maps to ARCHITECTURE Postgres bullet: **Imports / rough occurrences**.

### Arguments

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `repo` | string | required | Repo handle (see `RepoRef`) |
| `path_prefix` | string | `""` | Repo-relative file path prefix; same normalization as `list_files` |
| `limit` | integer | `200` | Maximum import rows returned |

### Result

```json
{
  "found": true,
  "imports": [
    {
      "file": "internal/handler/handler.go",
      "imported_path": "github.com/repomagic/eval/fixtures/cross-package-chain/internal/svc",
      "alias": null,
      "is_dot": false,
      "is_blank": false,
      "start_line": 4,
      "end_line": 4
    }
  ]
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `found` | yes | `false` when repo not in inventory |
| `imports` | when found | Sorted by `file` ascending, then `start_line`; empty when no matching imports |

### Semantics

- Scope rows to **`repo.last_successful_index_run_id`** — same snapshot as `list_files`, `find_symbol`, and `repo_info` counts.
- Prefix match on **importing file path**: same rules as `list_files` (`path_prefix` normalized; `path LIKE prefix || '%'`).
- `found=false` when repo unknown.
- `found=true` with empty `imports` when repo exists but has no successful index run yet, or prefix matches no files with imports.
- Does not return symbol definitions, call edges, or resolved package paths — use `find_symbol` and structure tools.

### Error / empty behavior

Consistent with v0 inventory tools: no separate error enum. Unknown repo → `found=false`. Honest empty → `found=true`, `imports=[]`.

---

## Tool: `list_index_runs`

Answer audit questions about ingest history: *When did index runs happen? Did the last run fail? What did run 42 claim?*

Complements `repo_info`, which exposes only the **last successful** run via `last_indexed_at` and `index_status`.

### Arguments

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `repo` | string | required | Repo handle |
| `status` | `IndexStatus` | omit = all | Filter by run status |
| `limit` | integer | `50` | Maximum runs returned |

### Result

```json
{
  "found": true,
  "runs": [
    {
      "id": 11,
      "status": "succeeded",
      "started_at": "2026-08-08T10:00:00Z",
      "finished_at": "2026-08-08T10:00:05Z",
      "error_message": null,
      "is_current": true
    },
    {
      "id": 10,
      "status": "failed",
      "started_at": "2026-08-08T09:50:00Z",
      "finished_at": "2026-08-08T09:50:30Z",
      "error_message": "extract: unsupported language",
      "is_current": false
    }
  ]
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `found` | yes | `false` when repo not in inventory |
| `runs` | when found | Sorted by `started_at` descending (newest first); empty when repo has no runs |

### Relationship to `repo_info`

| `repo_info` field | Source |
|-------------------|--------|
| `last_indexed_at` | `finished_at` of the run where `id = repo.last_successful_index_run_id` |
| `index_status` | `status` of that same run (always `succeeded` when `last_indexed_at` is set) |

`list_index_runs` exposes **all** runs (including `running` and `failed`). Use it when operators or harness need failure history; use `repo_info` for the current indexed snapshot.

### Semantics

- `is_current=true` on at most one run per repo (the last **successful** run pointer).
- Failed runs remain in history with `error_message` populated.
- `found=false` when repo unknown; `found=true` with `runs=[]` when repo exists but was never ingested.

---

## Worked examples

### Example 1 — Cross-package chain (`cross-package-chain`)

Fixture: [eval/fixtures/cross-package-chain/](../eval/fixtures/cross-package-chain/)

File [internal/handler/handler.go](../eval/fixtures/cross-package-chain/internal/handler/handler.go) imports `internal/svc`.

#### `list_imports` request

```json
{
  "repo": "eval/fixtures/cross-package-chain",
  "path_prefix": "internal/handler/",
  "limit": 50
}
```

#### `list_imports` response (illustrative)

```json
{
  "found": true,
  "imports": [
    {
      "file": "internal/handler/handler.go",
      "imported_path": "github.com/repomagic/eval/fixtures/cross-package-chain/internal/svc",
      "alias": null,
      "is_dot": false,
      "is_blank": false,
      "start_line": 4,
      "end_line": 4
    }
  ]
}
```

#### `list_index_runs` request

```json
{
  "repo": "eval/fixtures/cross-package-chain",
  "limit": 10
}
```

#### `list_index_runs` response (illustrative, after one successful ingest)

```json
{
  "found": true,
  "runs": [
    {
      "id": 10,
      "status": "succeeded",
      "started_at": "2026-08-08T10:00:00Z",
      "finished_at": "2026-08-08T10:00:05Z",
      "error_message": null,
      "is_current": true
    }
  ]
}
```

---

### Example 2 — Same-file chain (no imports)

Fixture: [eval/fixtures/same-file-chain/chain.go](../eval/fixtures/same-file-chain/chain.go) — single file, no import declarations.

#### `list_imports` request

```json
{
  "repo": "eval/fixtures/same-file-chain",
  "path_prefix": "",
  "limit": 50
}
```

#### `list_imports` response

```json
{
  "found": true,
  "imports": []
}
```

Honest empty: valid indexed repo with zero import rows in the last successful run.

---

## Contract violations (P13)

The following break this extension contract:

1. **Resolution smuggling:** returning resolved symbol IDs, call targets, or graph edge IDs in import rows.
2. **Snapshot drift:** returning imports or file facts from a run other than `last_successful_index_run_id` in `list_imports` (unless a future bet adds explicit `index_run_id` argument — **cut** for P13).
3. **Graph joins required:** import answers that require Neo4j traversal.
4. **Invented history:** index runs not backed by `inventory.index_run` rows.

---

## Agent / harness alignment

1. Use `list_imports` after `list_files` to see what a package depends on before structure/path queries.
2. Use `list_index_runs` when `repo_info` shows stale or missing data — distinguish “never indexed” from “last run failed”.
3. **Dev harness (P15):** Postgres/inventory failures still → Supervisor `inventory` stop + HITL; new tools do not bypass HITL.

Implementers: Pydantic models in [`src/repomagic/mcp/inventory_contract.py`](../src/repomagic/mcp/inventory_contract.py), queries in [`src/repomagic/inventory/queries.py`](../src/repomagic/inventory/queries.py), agent-facing contract in [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) (P13 scopes 838–840 shipped).

---

## Cuts (recorded)

| Deferred | Reason |
|----------|--------|
| Neo4j `:IMPORTS` / `:CONTAINS` / `:ENTRY_REACHES` | Requires extract/resolve emit + graph writers; out of small_batch |
| Neo4j GDS analytics | Pitch rabbit hole; no consumer in harness v0 |
| Eval suite metadata tables/tools | Schema “Later” only; no ingest writer |
| Formal JSON Schema files | Pydantic + markdown SoT; pitch rabbit hole |
| Numeric confidence / barium | STAGE_IR / structure scope; not inventory facts |
| R4/R5 name-collision pinning | **P18** / **P19** |
| Zoekt incremental / cross-repo | **P16** / **P17** |
| `index_run_id` argument on fact tools | Re-index audit via `list_index_runs` + SQL; explicit run pinning cut for P13 |

---

## Done when

### Scope 837 (this document)

- This doc exists with locked appetite, tool specs, examples, and cuts.
- Sufficient for scope **838** to implement without reopening appetite.

### Pitch P13 (scopes 837–840)

- Chosen tools implemented with tests (**838**, **839**).
- [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) and deferred pointers updated (**840**).
- Remainder explicitly cut in docs (this section + INVENTORY_SCHEMA / GRAPH_SCHEMA / STAGE_IR “Later” tables).
- Shape Up: P13 scopes done; `next` leaves P13.

---

## Changelog

### 0.2.0

- P13 scope 840: docs closeout — merged tools into [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md); deferred pointers updated; P13 shipped in MVP/CHARTER/ARCHITECTURE

### 0.1.0

- P13 scope 837: initial shaping contract — `list_imports`, `list_index_runs`; graph/GDS/JSON Schema/eval metadata cut.
