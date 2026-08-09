# Graph Store + Provenance Schema — Sketch (v0)

## Purpose

Define the **Neo4j property-graph structure store** and **Postgres 3NF provenance schema** for H2 dual-store: persistent structural claims (callers/callees/paths) with confidence, linked to evidence records. Shaped in H2 scope 33; Postgres Alembic migration and SQLAlchemy models landed in P5 scope 38; Neo4j schema bootstrap and structure writers landed in P5 scope 39; ingest orchestration landed in P5 scope 41 (`ingest_repo`); Neo4j-backed structure MCP cutover landed in P5 scope 45.

Related docs: [ARCHITECTURE.md](./ARCHITECTURE.md) § Graph store, D1/D2; [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md) (Postgres facts); [STAGE_IR.md](./STAGE_IR.md) (`ResolvedEdge`, `EdgeEvidence`, `UnresolvedCall`); sibling H2 scopes: inventory MCP contract (scope 34), Zoekt MCP contract (scope 35).

---

## Tech choice (locked for H2)

| Decision | Choice |
|----------|--------|
| Structure store | **Neo4j Community Edition** (disk-backed, local Docker) |
| Provenance SoT | **Postgres schema `provenance`** (3NF) |
| Multi-repo model | **Always-on:** all indexed repos queryable without per-query load/evict |
| Scale target | **~1000 local repos** (design capacity; sizing notes below) |
| Neo4j layout | **One** Neo4j database; isolate repos with `repo_id` (+ `index_run_id`) on nodes and relationships — not one Neo4j database per repo |

### Why Neo4j (not Memgraph / FalkorDB / AGE)

- **Always-on at scale:** In-memory-first engines (Memgraph, FalkorDB) require RAM proportional to all indexed graphs. Always-on ~1000 repos implies disk-backed storage with a tunable page cache — Neo4j’s default model.
- **Path-centric product:** Variable-length traversal (`path`, entry→sink) is the core MCP surface; native graph storage fits better than Postgres recursive CTEs or Apache AGE’s Cypher wrapper.
- **Replaceable boundary:** Writers and query code sit behind stage contracts ([ARCHITECTURE.md](./ARCHITECTURE.md) D8); Neo4j is the H2 default, not a permanent lock-in.

### Why not hot-set / load-on-demand

The product must answer path questions across any indexed repo without an explicit “activate repo graph” step. Inventory catalog in Postgres can list 1000 repos; structure queries must work immediately after index completes.

### Local sizing (always-on ~1000 repos)

Rough planning numbers (not benchmarked in this scope):

| Assumption | Order of magnitude |
|------------|-------------------|
| Medium repo | ~100k–500k symbols, ~0.5M–2M `CALLS` edges |
| 1000 repos (not all huge) | Tens of millions of nodes/relationships on disk |
| RAM | Size Neo4j page cache to working set; store grows on disk. Rule of thumb: `pagecache ≈ 1.2 × expected store size` for hot paths (see Neo4j ops docs). |
| Query pattern | Filter every traversal by `repo_id` (and usually `index_run_id` or “latest successful run”) |

Reference compose service and `.env` keys: [`docker/compose.yml`](../docker/compose.yml), [`.env.example`](../.env.example).

---

## Division of labor

| Store | Holds | Example questions |
|-------|-------|-------------------|
| **Postgres `inventory`** | Facts from ingest/extract | Where is this repo? Where is `CreateTask`? |
| **Neo4j** | Structural nodes/edges for traversal | Callers/callees of X; path entry→sink with hop confidence |
| **Postgres `provenance`** | Evidence and unresolved call sites (SoT) | Why is this edge confident? Which import supported resolution? What call sites failed? |
| **Zoekt** (scope 35) | Lexical search | Find string/pattern; not structural truth |

Neo4j relationships carry **thin** filter props (`confidence`, `method`, `call_site_id`) plus pointers (`evidence_id`, `edge_id`). Rich provenance lives in Postgres.

```mermaid
flowchart LR
  ingest[Ingest_Extract_Resolve] --> inv[(Postgres_inventory)]
  ingest --> prov[(Postgres_provenance)]
  ingest --> neo[(Neo4j_structure)]
  mcp[MCP_structure_tools] --> neo
  mcp --> prov
```

---

## Identity spine

Shared with [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md) and [STAGE_IR.md](./STAGE_IR.md):

| Id | Format / source | Used by |
|----|-----------------|---------|
| `repo_id` | `inventory.repo.id` (bigint) | All graph nodes/rels; provenance FKs |
| `index_run_id` | `inventory.index_run.id` | Version snapshot; provenance FKs |
| `symbol_id` | IR `Symbol.id` (e.g. `sym:samefilechain.Mid`) | Neo4j `Symbol.symbol_id`; inventory `extract_symbol_id` |
| `call_site_id` | IR `CallSite.id` (e.g. `cs:…/chain.go:7`) | Edge + evidence |
| `import_id` | IR `Import.id` (e.g. `imp:…`) | `:IMPORTS` rel; optional on `provenance.evidence` for CALLS resolution |
| `edge_id` | Deterministic string (below) | Neo4j rel + `provenance.evidence.edge_id` (CALLS only) |
| `evidence_id` | `provenance.evidence.id` (uuid or bigint) | Neo4j rel pointer → Postgres SoT |

### Deterministic `edge_id`

**`:CALLS`** — one row per resolved call edge per index run:

```text
edge:{repo_id}:{index_run_id}:{from_symbol_id}:{to_symbol_id}:{call_site_id}
```

**`:IMPORTS`** — one rel per import declaration per index run (P21):

```text
imports:{repo_id}:{index_run_id}:{import_id}
```

Re-index creates a new `index_run_id` and new edges. Prior run rows may be garbage-collected with the run or kept for audit (build scope decision).

### Cross-store join

```text
Neo4j (:Symbol)-[:CALLS { evidence_id, edge_id, confidence, method, ... }]->(:Symbol)
                              │
                              └──► provenance.evidence.id  (Postgres SoT)
```

MCP path tools: traverse in Neo4j → batch-fetch `provenance.evidence` by `evidence_id` for hop explanations.

---

## Neo4j property-graph model

Reference Cypher: [`schema/graph/`](../schema/graph/).

### Database layout

- **Single database** (default `neo4j` in Community Edition).
- Every node and relationship includes **`repo_id`** (bigint as integer property).
- **`index_run_id`** on relationships (and optionally nodes) identifies the snapshot that wrote them.
- Queries **must** filter `repo_id` (and, for product answers, the repo’s `last_successful_index_run_id` from inventory).

### Node labels

#### `:Symbol`

Callable/type symbols used in path traversal. Maps from IR `Symbol` + inventory location.

| Property | Required | Notes |
|----------|----------|-------|
| `repo_id` | yes | FK logical link to `inventory.repo` |
| `symbol_id` | yes | IR / inventory `extract_symbol_id` |
| `name` | yes | Short name |
| `qualified_name` | no | e.g. `samefilechain.Mid` |
| `kind` | yes | `func` \| `method` \| `type` \| … |
| `file_path` | yes | Repo-relative path (denormalized for MCP location without Postgres join) |
| `start_line` | yes | 1-based |
| `end_line` | no | 1-based inclusive |
| `package_path` | no | Module path |
| `index_run_id` | yes | Run that wrote this node |

**Constraint (sketch):** unique on `(repo_id, symbol_id)` for the active snapshot strategy (see reference Cypher).

#### `:Entry` / `:Sink` (optional labels)

Entry/sink candidates from IR `EntryCandidate` / `SinkCandidate`. v0 may use `:Symbol` with boolean props `is_entry` / `is_sink` and `sink_kind` instead of separate labels — implementers pick one; this sketch documents both:

| Approach | When |
|----------|------|
| Separate labels `:Entry`, `:Sink` | Clearer path termination queries |
| Props on `:Symbol` | Fewer node duplicates when entry/sink is also a symbol |

Recommended for implementers: **props on `:Symbol`** (`is_entry`, `is_sink`, `sink_kind`) to avoid splitting the same IR symbol across labels.

#### `:File` (P21)

Source files for import traversal. Maps from `inventory.file` / IR `Import.file`.

| Property | Required | Notes |
|----------|----------|-------|
| `repo_id` | yes | Partition key |
| `path` | yes | Repo-relative path |
| `index_run_id` | yes | Run that wrote this node |
| `language` | no | From inventory when known |

**Constraint:** unique on `(repo_id, path)`.

#### `:Package` (P21)

Module/package identity for import targets. Maps from IR `Import.imported_path` / `inventory.import_decl.imported_path`. External and stdlib paths are valid targets without resolving to a file.

| Property | Required | Notes |
|----------|----------|-------|
| `repo_id` | yes | Partition key |
| `module_path` | yes | Import path string |
| `index_run_id` | yes | Run that wrote this node |

**Constraint:** unique on `(repo_id, module_path)`.

### Relationship types

#### `:CALLS` (v0 primary)

Directed resolved call edge. Maps from IR `ResolvedEdge`.

| Property | Required | Notes |
|----------|----------|-------|
| `repo_id` | yes | Partition key |
| `index_run_id` | yes | Snapshot |
| `edge_id` | yes | Deterministic id (unique per run) |
| `evidence_id` | yes | → `provenance.evidence.id` |
| `call_site_id` | yes | IR call site |
| `confidence` | yes | `confident` \| `hypothesis` |
| `method` | yes | `same_file_ast` \| `import_resolved` \| `name_heuristic` |

#### `:IMPORTS` (P21)

Directed import declaration edge. Maps from IR `Import` / `inventory.import_decl`.

| Property | Required | Notes |
|----------|----------|-------|
| `repo_id` | yes | Partition key |
| `index_run_id` | yes | Snapshot |
| `edge_id` | yes | Deterministic id (unique) |
| `import_id` | yes | IR `Import.id`; join to inventory |
| `alias` | no | Local alias if any |
| `is_dot` | yes | Dot import |
| `is_blank` | yes | Blank identifier import |
| `confidence` | yes | Always `confident` for extract facts |
| `method` | yes | Always `extract_decl` |

**Provenance:** inventory `import_decl` is SoT. Do not add import rows to `provenance.evidence` (CALLS-shaped). See [P21_GRAPH_IMPORTS.md](./P21_GRAPH_IMPORTS.md).

Reserved for later (cut from P13): `:CONTAINS`, `:ENTRY_REACHES` (ARCHITECTURE graph bullets).

### Indexes (Neo4j)

See [`schema/graph/indexes.cypher`](../schema/graph/indexes.cypher). Minimum:

- `Symbol(repo_id, symbol_id)` — lookup by handle
- `Symbol(repo_id, qualified_name)` — MCP symbol resolution
- `CALLS(repo_id, confidence)` — confident-only traversals
- `CALLS(edge_id)` — idempotent upsert / evidence join
- `File(repo_id, path)` — file lookup for import queries
- `Package(repo_id, module_path)` — package lookup
- `IMPORTS(repo_id, index_run_id)` — import traversal by run
- `IMPORTS(import_id)` — join to inventory

---

## Postgres `provenance` schema

Reference DDL: [`schema/provenance/reference.sql`](../schema/provenance/reference.sql).

Separate from `inventory` and `shapeup`. 3NF: evidence is normalized; edge filter fields duplicated on Neo4j for traversal performance only.

```mermaid
erDiagram
  repo ||--o{ index_run : has
  repo ||--o{ evidence : claims
  index_run ||--o{ evidence : writes
  repo ||--o{ unresolved : reports
  index_run ||--o{ unresolved : reports
```

### `provenance.evidence`

One row per structural claim (typically 1:1 with a `:CALLS` relationship).

| Column | Type | Required | Notes |
|--------|------|----------|-------|
| `id` | `uuid` PK | yes | Exposed as `evidence_id` on Neo4j rel |
| `edge_id` | `text` | yes | Deterministic; **unique** per `index_run_id` |
| `repo_id` | `bigint` FK → `inventory.repo` | yes | |
| `index_run_id` | `bigint` FK → `inventory.index_run` | yes | |
| `from_symbol_id` | `text` | yes | IR caller |
| `to_symbol_id` | `text` | yes | IR callee |
| `call_site_id` | `text` | yes | |
| `import_id` | `text` | no | IR import used in resolution |
| `confidence` | enum | yes | `confident` \| `hypothesis` |
| `method` | enum | yes | Same closed set as MCP / STAGE_IR |
| `note` | `text` | no | Human/debug (IR `EdgeEvidence.note`) |
| `payload` | `jsonb` | no | Reserved: barium traces, validator refs |
| `created_at` | `timestamptz` | yes | |

**3NF:** `confidence` / `method` on evidence mirror Neo4j for SQL-only audits; not duplicated onto inventory tables.

### `provenance.unresolved`

Call sites with no accepted resolved edge (IR `UnresolvedCall`).

| Column | Type | Required | Notes |
|--------|------|----------|-------|
| `id` | `bigserial` PK | yes | |
| `repo_id` | `bigint` FK | yes | |
| `index_run_id` | `bigint` FK | yes | |
| `call_site_id` | `text` | yes | **Unique** per `index_run_id` |
| `reason` | enum | yes | `no_candidate` \| `ambiguous` \| `framework_opaque` \| `other` |
| `candidates_considered` | `int` | no | |
| `note` | `text` | no | |
| `created_at` | `timestamptz` | yes | |

---

## Populate timing

| Stage | Neo4j | Postgres `provenance` |
|-------|-------|------------------------|
| **Resolve** | — | — |
| **Store (orchestration shipped P5 scope 41)** | Upsert `:Symbol` nodes; create `:CALLS` rels with `evidence_id`; upsert `:File` / `:Package`; create `:IMPORTS` rels (P21 scope 976) | Insert `evidence` rows first (generate `id`); insert `unresolved` |
| **Re-index success** | `delete_repo_structure(repo_id)` then write new run partition (includes `:IMPORTS`, `:File`, `:Package` per P21) | Same run boundary; GC old run optional |
| **Inventory** | No writes | No writes (inventory scope 32); `import_decl` written at extract |

Write order: **`provenance.evidence` → Neo4j `:CALLS`** so every relationship has a valid `evidence_id`. **`:File` / `:Package` → `:IMPORTS`** has no provenance prerequisite (inventory SoT).

---

## Example Cypher (structure queries)

Assume `:repo_id` = `7`, `:run_id` = `42`, entry symbol `sym:samefilechain.Entry`.

**Callees of `Mid` (confident only)**

```cypher
MATCH (caller:Symbol { repo_id: $repo_id, symbol_id: $from_symbol_id })
      -[r:CALLS]->(callee:Symbol)
WHERE r.repo_id = $repo_id
  AND r.index_run_id = $run_id
  AND r.confidence = 'confident'
RETURN callee.symbol_id, callee.qualified_name, callee.file_path,
       callee.start_line, r.method, r.call_site_id, r.evidence_id;
```

**Bounded path toward sinks (hypothesis optional)**

```cypher
MATCH path = (entry:Symbol { repo_id: $repo_id, symbol_id: $entry_symbol_id })
             -[:CALLS*1..8]->(sink:Symbol)
WHERE ALL(r IN relationships(path) WHERE r.repo_id = $repo_id AND r.index_run_id = $run_id)
  AND ALL(r IN relationships(path) WHERE r.confidence = 'confident' OR $include_hypotheses)
  AND sink.is_sink = true
RETURN path;
```

**Callers (1-hop incoming)**

```cypher
MATCH (caller:Symbol)-[r:CALLS]->(target:Symbol { repo_id: $repo_id, symbol_id: $target_symbol_id })
WHERE r.repo_id = $repo_id AND r.index_run_id = $run_id
  AND ($min_confidence IS NULL OR r.confidence = $min_confidence)
RETURN caller, r;
```

**Imports from a file (P21)**

```cypher
MATCH (f:File { repo_id: $repo_id, path: $file_path })
      -[r:IMPORTS]->(p:Package)
WHERE r.repo_id = $repo_id AND r.index_run_id = $run_id
RETURN p.module_path, r.import_id, r.alias, r.is_dot, r.is_blank;
```

---

## Example SQL (provenance enrichment)

After Neo4j returns `evidence_id` values:

```sql
SELECT e.id, e.edge_id, e.from_symbol_id, e.to_symbol_id,
       e.call_site_id, e.import_id, e.confidence, e.method, e.note
FROM provenance.evidence e
WHERE e.id = ANY(:evidence_ids::uuid[]);
```

**Unresolved on a symbol’s outgoing call sites (audit)**

```sql
SELECT u.call_site_id, u.reason, u.candidates_considered, u.note
FROM provenance.unresolved u
JOIN inventory.repo r ON r.id = u.repo_id
WHERE r.local_path = :repo_path
  AND u.index_run_id = r.last_successful_index_run_id;
```

**What did index run 42 claim? (SQL-only audit)**

```sql
SELECT edge_id, from_symbol_id, to_symbol_id, confidence, method
FROM provenance.evidence
WHERE repo_id = :repo_id AND index_run_id = 42
ORDER BY call_site_id;
```

---

## Worked mini-example (same-file control)

Fixture: [`eval/fixtures/same-file-chain/chain.go`](../eval/fixtures/same-file-chain/chain.go). Assume `repo_id = 1`, `index_run_id = 10`.

**Inventory** (abbreviated): symbols `Entry`, `Mid`, `SinkDB` in one file — see [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md).

**Neo4j nodes** (3 `:Symbol`)

| symbol_id | qualified_name | file_path | is_sink |
|-----------|----------------|-----------|---------|
| `sym:samefilechain.Entry` | `samefilechain.Entry` | `eval/fixtures/same-file-chain/chain.go` | false |
| `sym:samefilechain.Mid` | `samefilechain.Mid` | same | false |
| `sym:samefilechain.SinkDB` | `samefilechain.SinkDB` | same | true |

**`:CALLS` relationships** (2 edges)

| from | to | confidence | method | call_site_id |
|------|-----|------------|--------|--------------|
| Entry | Mid | confident | same_file_ast | `cs:…/chain.go:7` |
| Mid | SinkDB | confident | same_file_ast | `cs:…/chain.go:12` |

**`provenance.evidence`** (2 rows): each with generated `id`, matching `edge_id`, same `call_site_id` / `method` / `note` as IR `EdgeEvidence`.

Path query Entry→sink returns two hops; MCP enriches each hop from Postgres by `evidence_id`.

---

## IR field mapping

| IR type ([`ir.py`](../src/repomagic/stages/ir.py)) | Neo4j | Postgres `provenance` |
|-----------------------------------------------------|-------|------------------------|
| `Symbol.*` | `:Symbol` node props | — (location in `inventory.symbol`) |
| `ResolvedEdge.from/to_symbol_id` | `:CALLS` endpoints | `evidence.from/to_symbol_id` |
| `ResolvedEdge.call_site_id` | rel `call_site_id` | `evidence.call_site_id` |
| `ResolvedEdge.confidence`, `method` | rel props | `evidence.confidence`, `method` |
| `EdgeEvidence.call_site_id`, `import_id`, `note` | rel `call_site_id`; rest in Postgres | `evidence.*` |
| `UnresolvedCall.*` | — (optional future `:UNRESOLVED` marker) | `unresolved.*` |
| `EntryCandidate`, `SinkCandidate` | `:Symbol` entry/sink props | — |
| `Import.*` | `:IMPORTS` rel props; `:File` / `:Package` endpoints | `inventory.import_decl.*` (SoT) |

---

## Non-goals (this document)

| Deferred to | Topic |
|-------------|-------|
| ~~H2 scope 34~~ | ~~Inventory MCP tool contract~~ → [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) |
| ~~H2 scope 35~~ | ~~Zoekt MCP product surface~~ → [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md) |
| ~~P5 scope 38~~ | ~~Alembic migration, SQLAlchemy models~~ → `alembic/versions/004_provenance_schema.py`, `src/repomagic/provenance/` |
| ~~P5 scope 39~~ | ~~Neo4j constraints/indexes + structure writers~~ → `src/repomagic/graph/` |
| ~~P5 scope 41~~ | ~~Dual-store ingest orchestration~~ → `src/repomagic/ingest/orchestrate.py` |
| ~~P5 scope 45~~ | ~~Replace in-memory [`GraphIndex`](../src/repomagic/query/graph.py) with Neo4j-backed MCP~~ → [`src/repomagic/query/store.py`](../src/repomagic/query/store.py), [`src/repomagic/graph/queries.py`](../src/repomagic/graph/queries.py) |
| ~~P21 scope 975~~ | ~~`:IMPORTS` design + GRAPH_SCHEMA delta~~ → [P21_GRAPH_IMPORTS.md](./P21_GRAPH_IMPORTS.md) |
| P21 scope 976–977 | `:IMPORTS` writers + query/MCP proof | |
| Later | `:CONTAINS` / `:ENTRY_REACHES` edges (cut from P13) |
| Later | Barium `payload` schema, GDS analytics (cut from P13) |
| Out of scope | Benchmarking 1000-repo ingest (capacity target documented only) |

---

## Done-when (this document)

Implementers of the graph + provenance stores can:

1. Stand up Neo4j CE from [`docker/compose.yml`](../docker/compose.yml) using [`.env.example`](../.env.example) keys.
2. Apply reference constraints/indexes from [`schema/graph/`](../schema/graph/) without inventing new node/rel kinds beyond this sketch.
3. ~~Create Alembic DDL for schema `provenance` from [`schema/provenance/reference.sql`](../schema/provenance/reference.sql).~~ → P5 scope 38: `004_provenance_schema.py`, `src/repomagic/provenance/`
4. Map every ARCHITECTURE § Graph store bullet (nodes, edges, confidence, method, provenance links) to Neo4j + `provenance` tables.
5. Persist IR `ResolvedEdge`, `EdgeEvidence`, and `UnresolvedCall` without ad-hoc columns.
6. Answer ARCHITECTURE graph agent questions (callers/callees/path with confidence) via Cypher filtered by `repo_id`, enriched from Postgres by `evidence_id`.
7. Support always-on multi-repo layout (single Neo4j DB, `repo_id` partition) with design notes for ~1000 repos.
8. ~~Keep product writers and live MCP handlers explicitly deferred to build scopes~~ → writers shipped (39); orchestration (41), Neo4j MCP cutover (45), inventory MCP (42), and Zoekt MCP (43) shipped.

---

## Changelog

### 0.5.0

- P21 scope 975: `:IMPORTS` relationship spec; `:File` and `:Package` node labels; deterministic `imports:…` edge ids; inventory SoT policy; reference Cypher delta in [`schema/graph/`](../schema/graph/). Writers deferred to scope 976.

### 0.4.0

- P5 scope 45: Neo4j-backed structure MCP cutover — read queries in [`src/repomagic/graph/queries.py`](../src/repomagic/graph/queries.py); store query layer in [`src/repomagic/query/store.py`](../src/repomagic/query/store.py); tests in [`tests/test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py).

### 0.3.0

- P5 plan alignment: writers shipped (39); populate timing updated; ingest orchestration (41) and Neo4j MCP cutover (45) scoped separately.

### 0.2.0

- P5 scope 39: Neo4j driver + Settings Bolt fields; `apply_graph_schema` runs reference constraints/indexes; `write_structure_run` persists `:Symbol` / `:CALLS` with provenance evidence first (`src/repomagic/graph/`).

### 0.1.0

- Initial shaping doc (H2 scope 33): Neo4j CE structure store, Postgres `provenance` schema, cross-store `evidence_id` join, always-on ~1000-repo target, reference artifacts under `schema/graph/` and `schema/provenance/`.
