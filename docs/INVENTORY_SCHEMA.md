# Postgres Inventory Schema — 3NF Sketch (v0)

## Purpose

Define the **Postgres 3NF product inventory schema** for H2 dual-store: factual metadata about indexed repos, files, symbols, and imports. Inventory shaped in H2 scope 32; Alembic migration and SQLAlchemy models landed in P5 scope 37; ingest writers landed in P5 scope 40 (`src/repomagic/inventory/writers.py`); dual-store ingest orchestration landed in P5 scope 41 (`src/repomagic/ingest/ingest_repo`).

Related docs: [ARCHITECTURE.md](./ARCHITECTURE.md) § Postgres (3NF) — facts and inventory, D1/D6; [STAGE_IR.md](./STAGE_IR.md) (extract IR field shapes); sibling H2 scopes: graph store + provenance ([GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md), scope 33), inventory MCP contract ([INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md), scope 34).

---

## Division of labor

| Store | Holds | Example questions |
|-------|-------|-------------------|
| **Postgres `inventory`** | High-confidence facts from ingest/extract | Where is this repo? When indexed? File count? Where is `CreateTask`? |
| **Neo4j** ([GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md), scope 33) | Structure claims with confidence; traversal | Callers/callees, paths to sinks, hypothesis edges |
| **Postgres `provenance`** (scope 33) | Evidence + unresolved call sites (SoT) | Why is this edge confident? Which call sites failed? |

Inventory answers should be **reliable and boring**. Call sites, resolve edges, entry/sink candidates, and confidence tiers stay in the graph / IR pipeline — not in this schema.

---

## Schema name and layout

- Postgres schema: **`inventory`** (separate from planning schema `shapeup`).
- Reference DDL: [`schema/inventory/reference.sql`](../schema/inventory/reference.sql) (source sketch; migrated via Alembic revision `003`).
- Application models: [`src/repomagic/inventory/models.py`](../src/repomagic/inventory/models.py).
- Conventions: [AGENT_NOTES.md](./AGENT_NOTES.md) § Schema layout, 3NF default.

```mermaid
erDiagram
  repo ||--o{ index_run : has
  repo ||--o{ file : contains
  file ||--o{ symbol : declares
  file ||--o{ import_decl : declares
  symbol ||--o| symbol : parent
  index_run ||--o{ file : touched_by
  repo }o--|| index_run : last_successful
```

---

## Identity and path rules

Shared with [STAGE_IR.md](./STAGE_IR.md) and [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md):

| Rule | Detail |
|------|--------|
| File paths | Repo-relative, forward slashes, no leading `./` |
| Line numbers | 1-based, inclusive `end_line` when present |
| Symbol names | Human-readable (`TaskHandler.CreateTask`, `samefilechain.Mid`) |
| Repo identity | Canonical `local_path` (absolute filesystem path at index time) |

---

## Tables

### `inventory.repo`

Root entity for an indexed source tree.

| Column | Type | Required | Notes |
|--------|------|----------|-------|
| `id` | `bigint` PK | yes | Surrogate key |
| `local_path` | `text` | yes | Absolute path; **unique** |
| `remote_url` | `text` | no | Git remote if known |
| `summary` | `text` | no | Optional generated “what this repo solves” |
| `last_successful_index_run_id` | `bigint` FK → `index_run.id` | no | Nullable until first success; updated on successful run |
| `created_at` | `timestamptz` | yes | Row insert time |
| `updated_at` | `timestamptz` | yes | Last metadata touch |

**3NF:** Language counts and file counts are **not** stored on `repo`. They are derived from `file` rows (see Example SQL).

---

### `inventory.index_run`

One ingest/index attempt for a repo.

| Column | Type | Required | Notes |
|--------|------|----------|-------|
| `id` | `bigint` PK | yes | |
| `repo_id` | `bigint` FK → `repo.id` | yes | |
| `started_at` | `timestamptz` | yes | Run start |
| `finished_at` | `timestamptz` | no | Null while `status = running` |
| `status` | enum | yes | `running` \| `succeeded` \| `failed` |
| `error_message` | `text` | no | Populated when `status = failed` |
| `parse_version` | `text` | no | Pipeline component version string |
| `extract_version` | `text` | no | |
| `resolve_version` | `text` | no | |
| `stats` | `jsonb` | no | Non-relational rollups only (e.g. wall-clock ms); relational counts stay queryable |

**3NF:** One run row per attempt; files/symbols reference the run that last wrote them.

---

### `inventory.file`

One source file in a repo at last index.

| Column | Type | Required | Notes |
|--------|------|----------|-------|
| `id` | `bigint` PK | yes | |
| `repo_id` | `bigint` FK → `repo.id` | yes | |
| `path` | `text` | yes | Repo-relative; **unique** with `repo_id` |
| `language` | `text` | yes | e.g. `go`, `python` |
| `content_hash` | `text` | yes | Hash of file bytes at index time |
| `size_bytes` | `bigint` | yes | |
| `mtime` | `timestamptz` | no | Source file mtime if available |
| `index_run_id` | `bigint` FK → `index_run.id` | yes | Run that last wrote this row |
| `updated_at` | `timestamptz` | yes | |

Maps from ingest walk + [STAGE_IR.md](./STAGE_IR.md) `ParseUnit` (`file`, `language`, `content_hash`).

---

### `inventory.symbol`

Extracted symbol facts (pre-resolution). Aligned with IR `Symbol` in [`src/repomagic/stages/ir.py`](../src/repomagic/stages/ir.py).

| Column | Type | Required | Notes |
|--------|------|----------|-------|
| `id` | `bigint` PK | yes | Surrogate key |
| `file_id` | `bigint` FK → `file.id` | yes | |
| `index_run_id` | `bigint` FK → `index_run.id` | yes | Run that wrote this row |
| `extract_symbol_id` | `text` | yes | IR `Symbol.id`; **unique** with `file_id` per run |
| `kind` | enum | yes | Closed set matching `SymbolKind`: `func`, `method`, `type`, `var`, `const`, `other` |
| `name` | `text` | yes | Short name |
| `qualified_name` | `text` | no | e.g. `samefilechain.Mid` |
| `package_path` | `text` | no | Module/import path for the declaring package (IR `package_id` resolved to path) |
| `receiver` | `text` | no | Method receiver type name |
| `start_line` | `int` | yes | 1-based |
| `end_line` | `int` | no | 1-based inclusive |
| `parent_symbol_id` | `bigint` FK → `symbol.id` | no | Container/nested symbol |

**3NF:** Location span lives on the symbol row; no duplicate `Location` table — file path comes from `file.path` join.

---

### `inventory.import_decl`

Import declarations (pre-resolution). Aligned with IR `Import`. Table name avoids SQL keyword `import`.

| Column | Type | Required | Notes |
|--------|------|----------|-------|
| `id` | `bigint` PK | yes | |
| `file_id` | `bigint` FK → `file.id` | yes | |
| `index_run_id` | `bigint` FK → `index_run.id` | yes | |
| `extract_import_id` | `text` | yes | IR `Import.id`; **unique** with `file_id` per run |
| `imported_path` | `text` | yes | e.g. `github.com/.../internal` |
| `alias` | `text` | no | Local alias if any |
| `is_dot` | `boolean` | yes | Dot import |
| `is_blank` | `boolean` | yes | Blank identifier import |
| `start_line` | `int` | yes | From IR `Location` |
| `end_line` | `int` | no | |

---

## Populate timing

| Stage | Inventory writes |
|-------|------------------|
| **Ingest** | `repo` (upsert by `local_path`), `index_run` (`running`), `file` rows from tree walk |
| **Extract** | `symbol`, `import_decl` from `ExtractBundle`; refresh `file.content_hash` / `language` if changed |
| **Run complete** | `index_run.status` → `succeeded` or `failed`; on success, set `repo.last_successful_index_run_id` |
| **Resolve / Store** | No inventory writes (graph scope 33); orchestrated via `ingest_repo` (P5 scope 41) alongside structure writers |

Incremental re-index: new `index_run`; upsert `file`/`symbol`/`import_decl` by natural keys; stale symbols/imports from prior runs may be deleted or marked in a future build scope.

---

## Example SQL (ARCHITECTURE agent questions)

Assume `:repo_path` is the indexed repo’s `local_path`.

**Where is this repo on disk?**

```sql
SELECT local_path, remote_url
FROM inventory.repo
WHERE local_path = :repo_path;
```

**When was it last indexed?**

```sql
SELECT r.local_path, ir.finished_at AS last_indexed_at, ir.status
FROM inventory.repo r
JOIN inventory.index_run ir ON ir.id = r.last_successful_index_run_id
WHERE r.local_path = :repo_path;
```

**How many files? What languages?**

```sql
SELECT COUNT(*) AS file_count
FROM inventory.file f
JOIN inventory.repo r ON r.id = f.repo_id
WHERE r.local_path = :repo_path;

SELECT f.language, COUNT(*) AS files
FROM inventory.file f
JOIN inventory.repo r ON r.id = f.repo_id
WHERE r.local_path = :repo_path
GROUP BY f.language
ORDER BY files DESC;
```

**Where is function `CreateTask`?**

```sql
SELECT f.path, s.start_line, s.end_line, s.qualified_name
FROM inventory.symbol s
JOIN inventory.file f ON f.id = s.file_id
JOIN inventory.repo r ON r.id = f.repo_id
WHERE r.local_path = :repo_path
  AND s.name = 'CreateTask'
  AND s.kind IN ('func', 'method');
```

**List files under `internal/rest/`**

```sql
SELECT f.path, f.language, f.size_bytes
FROM inventory.file f
JOIN inventory.repo r ON r.id = f.repo_id
WHERE r.local_path = :repo_path
  AND f.path LIKE 'internal/rest/%'
ORDER BY f.path;
```

---

## Worked mini-example (R2 slice)

Illustrative rows for [`eval/fixtures/r2-slice/`](../eval/fixtures/r2-slice/) after a successful index run. Values abbreviated.

**`repo`**

| local_path | remote_url | last_successful_index_run_id |
|------------|------------|------------------------------|
| `/…/eval/fixtures/r2-slice` | `github.com/MarioCarrion/todo-api-microservice-example` | `42` |

**`file`** (sample)

| path | language | content_hash |
|------|----------|--------------|
| `internal/rest/task_handler.go` | `go` | `sha256:…` |
| `internal/service/task.go` | `go` | `sha256:…` |

**`symbol`** (sample)

| file | name | kind | start_line | qualified_name |
|------|------|------|------------|----------------|
| `internal/rest/task_handler.go` | `CreateTask` | `method` | 36 | `rest.TaskHandler.CreateTask` |
| `internal/rest/task_handler.go` | `TaskHandler` | `type` | 25 | `rest.TaskHandler` |

**`import_decl`** (sample)

| file | imported_path | alias |
|------|---------------|-------|
| `internal/rest/task_handler.go` | `github.com/MarioCarrion/todo-api-microservice-example/internal` | (null) |

Control fixture [`eval/fixtures/same-file-chain/chain.go`](../eval/fixtures/same-file-chain/chain.go) would produce symbols `Entry`, `Mid`, `SinkDB` in one `file` row — inventory records locations only; the Entry→Mid→SinkDB path lives in the graph.

---

## IR field mapping

| IR type ([`ir.py`](../src/repomagic/stages/ir.py)) | Inventory home |
|-----------------------------------------------------|----------------|
| `ParseUnit.file`, `language`, `content_hash` | `file.path`, `file.language`, `file.content_hash` |
| `Symbol.id` | `symbol.extract_symbol_id` |
| `Symbol.kind`, `name`, `qualified_name`, `receiver`, `parent_symbol_id` | `symbol.*` columns |
| `Symbol.package_id` | `symbol.package_path` (resolved module path) |
| `Symbol.location` | `file.path` + `symbol.start_line` / `end_line` |
| `Import.*` | `import_decl.*` |
| `CallSite`, `EntryCandidate`, `SinkCandidate`, `ResolveResult` | **Not inventory** → graph / IR only |

---

## Non-goals (this document)

| Deferred to | Topic |
|-------------|-------|
| ~~H2 scope 33~~ | ~~Graph nodes/edges, confidence, provenance records~~ → [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md) |
| ~~H2 scope 34~~ | ~~Inventory MCP tool contract (`repo_info`, `find_symbol`, etc.)~~ → [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) |
| ~~H2 scope 35~~ | ~~Zoekt MCP product surface~~ → [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md) |
| ~~P5 scope 37~~ | ~~Alembic migration, SQLAlchemy models~~ → `alembic/versions/003_inventory_schema.py`, `src/repomagic/inventory/` |
| ~~P5 scope 40~~ | ~~Ingest writers~~ → `src/repomagic/inventory/writers.py` |
| ~~P5 scope 41~~ | ~~Dual-store ingest orchestration~~ → `src/repomagic/ingest/orchestrate.py` |
| ~~P13~~ | ~~MCP `list_imports` / `list_index_runs`~~ → [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md), [P13_INVENTORY_GRAPH_EXTENSIONS.md](./P13_INVENTORY_GRAPH_EXTENSIONS.md) |
| Later | Eval suite metadata tables, barium enrichment |
| Out of scope | Call sites, resolve edges, entry/sink candidates in Postgres |

---

## Done-when (this document)

Implementers of the inventory store can:

1. Create Alembic DDL for schema `inventory` from [`schema/inventory/reference.sql`](../schema/inventory/reference.sql) without inventing new entities.
2. Map every ARCHITECTURE § Postgres inventory bullet (repos, files, symbols, imports, index runs) to a table/column.
3. Persist IR `Symbol` and `Import` fields without ad-hoc columns.
4. Answer ARCHITECTURE example agent questions with SQL only (no graph joins required).
5. ~~Keep graph structure and product writers explicitly deferred to build scopes~~ → writer libraries shipped (40); orchestration (41) and live MCP (42) shipped; Zoekt handlers shipped (43) in sibling doc.

---

## Changelog

### 0.4.0

- P5 plan alignment: writers shipped (40); orchestration scoped separately (41).

### 0.3.0

- P5 scope 40: Inventory ingest writers under `src/repomagic/inventory/writers.py` (populate timing: ingest, extract, run complete).

### 0.2.0

- P5 scope 37: Alembic migration `003` and SQLAlchemy models under `src/repomagic/inventory/`.

### 0.1.0

- Initial shaping doc (H2 scope 32): 3NF `inventory` schema sketch, IR alignment, example SQL, reference DDL under `schema/inventory/`.
