# Neo4j :IMPORTS graph edges (P21)

## Purpose

Shape pitch **P21** — ship Neo4j `:IMPORTS` edges from existing extract/inventory facts so structure queries can traverse import relationships in the graph store. Builds on P13 inventory MCP extensions (Postgres facts only).

Related: [P13_INVENTORY_GRAPH_EXTENSIONS.md](./P13_INVENTORY_GRAPH_EXTENSIONS.md), [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md), [STAGE_IR.md](./STAGE_IR.md), [CHARTER.md](./CHARTER.md).

---

## Pitch (locked)

| Field | Value |
|-------|-------|
| Problem | P13 shipped inventory import facts but cut Neo4j `:IMPORTS` / `:CONTAINS` / `:ENTRY_REACHES`; structure queries cannot traverse import relationships in the graph store. |
| Solution | Ship Neo4j `:IMPORTS` from existing extract/inventory facts; writers + query/MCP surface as needed. |
| Appetite | `small_batch` |
| Done when | `:IMPORTS` edges written on ingest with tests; graph/query proof; GRAPH_SCHEMA and contract docs updated; cuts recorded. |
| Rabbit holes | Neo4j GDS analytics; full `:CONTAINS` / `:ENTRY_REACHES` sprawl; numeric confidence without suite consumers. |
| No-gos | GDS; numeric confidence; Labeler fleet (P22); NestJS pack (P23); barium (killed). |

---

## Appetite (locked)

| In | Out |
|----|-----|
| Neo4j `:IMPORTS` from existing `inventory.import_decl` / extract facts | Neo4j GDS analytics |
| Structure writers during ingest | `:CONTAINS` / `:ENTRY_REACHES` (defer) |
| Query layer or MCP proof of import traversal | Numeric confidence scores |
| GRAPH_SCHEMA + contract docs alignment | Formal JSON Schema for every IR type |

**Why this cut:** P13 proved inventory import facts via Postgres MCP. Graph import edges are the smallest structure-store increment that unlocks import-aware traversal without GDS or full containment modeling.

---

## Surface locked in scope 1

| In | Out |
|----|-----|
| `(:File)-[:IMPORTS]->(:Package)` endpoint model | File→File-only import edges |
| `:File` and `:Package` node labels | Package→Package-only aggregation |
| `:IMPORTS` from IR `Import` / `inventory.import_decl` | Smuggling imports onto `:Symbol` |
| Deterministic `edge_id` per import declaration | `provenance.evidence` rows for imports |
| Inventory `import_decl` remains SoT; Neo4j carries `import_id` pointer | Resolved import targets or call edges on import rels |
| Reindex delete contract extended for import nodes/rels | `:CONTAINS` / `:ENTRY_REACHES` |

### Graph model

```mermaid
flowchart LR
  FileNode[File] -->|IMPORTS| Pkg[Package]
  Sym[Symbol] -->|CALLS| Sym2[Symbol]
  Pkg -.->|CONTAINS deferred| FileNode
  Pkg -.->|CONTAINS deferred| Sym
```

**Endpoints:** `(:File)-[:IMPORTS]->(:Package)`

Import declarations are **file-scoped facts** (IR `Import.file`, `inventory.import_decl` via `file_id`). Targets are **module/package identity strings** (`imported_path`) — in-repo packages, external deps, and stdlib paths are all valid `:Package` nodes without resolving to a file (SCIP-like package identity).

#### `:File` node

| Property | Required | Notes |
|----------|----------|-------|
| `repo_id` | yes | Partition key |
| `path` | yes | Repo-relative path (matches `inventory.file.path`) |
| `index_run_id` | yes | Snapshot that wrote this node |
| `language` | no | From inventory `file.language` when known |

**Constraint:** unique on `(repo_id, path)`.

#### `:Package` node

| Property | Required | Notes |
|----------|----------|-------|
| `repo_id` | yes | Partition key |
| `module_path` | yes | IR `Import.imported_path` / `import_decl.imported_path` |
| `index_run_id` | yes | Snapshot that wrote this node |

External/stdlib targets use the same label with `module_path` set to the import path string. No separate “external” label in P21.

**Constraint:** unique on `(repo_id, module_path)`.

#### `:IMPORTS` relationship

Maps from IR `Import` / `inventory.import_decl`. One rel per import declaration per index run.

| Property | Required | Notes |
|----------|----------|-------|
| `repo_id` | yes | Partition key |
| `index_run_id` | yes | Snapshot |
| `edge_id` | yes | Deterministic id (unique) |
| `import_id` | yes | IR `Import.id` (e.g. `imp:…`); join to inventory |
| `alias` | no | Local alias if any |
| `is_dot` | yes | Dot import |
| `is_blank` | yes | Blank identifier import |
| `confidence` | yes | Always `confident` for extract facts |
| `method` | yes | Always `extract_decl` |

**Deterministic `edge_id`:**

```text
imports:{repo_id}:{index_run_id}:{import_id}
```

**Constraint:** unique on `edge_id`.

### Provenance policy

- **SoT:** Postgres `inventory.import_decl` (P13). These are extract facts, not resolved structural claims.
- **Do not** add import rows to `provenance.evidence` in P21 — that table is CALLS-shaped (`from_symbol_id`, `to_symbol_id`, `call_site_id`).
- Neo4j `:IMPORTS` carries `import_id` for cross-store join back to inventory/IR when MCP or query needs line span or file context.
- Resolution provenance for `:CALLS` (`evidence.import_id`) is unchanged and separate.

### Write and delete policy (scope 976 implements)

| Stage | Neo4j | Postgres |
|-------|-------|----------|
| **Extract** | — | `import_decl` rows (existing) |
| **Store** | Upsert `:File` nodes; upsert `:Package` nodes; create `:IMPORTS` rels | No new writes |
| **Re-index success** | Extend `delete_repo_structure(repo_id)` to remove `:IMPORTS`, then `:File` and `:Package`, alongside existing `:CALLS` and `:Symbol` | Same run boundary |

Write order within store: **`:File` / `:Package` nodes → `:IMPORTS` rels** (no provenance prerequisite).

### Rejected alternatives

| Alternative | Why rejected |
|-------------|--------------|
| `(:File)-[:IMPORTS]->(:File)` only | Fails for external/stdlib `imported_path` strings; weak for cross-package questions agents ask via `list_imports` |
| `(:Package)-[:IMPORTS]->(:Package)` only | Loses per-file declaration fidelity already in inventory and IR |
| Import edges on `:Symbol` | Fights ARCHITECTURE node sketch and P13 “no resolution smuggling” |
| `provenance.evidence` for imports | CALLS-shaped schema; inventory already holds import facts in 3NF |

### Design rationale (industry alignment)

- **Joern CPG:** separate FILE / PACKAGE / IMPORT layers — we adopt the layering idea, not the full CPG.
- **SCIP / Sourcegraph:** package path as stable dependency identity — external packages are first-class targets without indexing the whole tree.
- **Repomagic dual-store:** thin Neo4j edges + Postgres/inventory SoT; same `repo_id` / `index_run_id` partition pattern as `:CALLS`.

No new graph libraries. Writers continue using the Neo4j Python driver and reference Cypher in [`schema/graph/`](../schema/graph/).

---

## Example Cypher (scope 977 proof target)

Fixture: [`eval/fixtures/cross-package-chain/`](../eval/fixtures/cross-package-chain/). File `internal/handler/handler.go` imports `github.com/repomagic/eval/fixtures/cross-package-chain/internal/svc` (see [P13 example](./P13_INVENTORY_GRAPH_EXTENSIONS.md#example-1--cross-package-chain-cross-package-chain)).

**Which packages does a file import?**

```cypher
MATCH (f:File { repo_id: $repo_id, path: 'internal/handler/handler.go' })
      -[r:IMPORTS]->(p:Package)
WHERE r.repo_id = $repo_id
  AND r.index_run_id = $run_id
RETURN p.module_path, r.import_id, r.alias, r.is_dot, r.is_blank;
```

Expected result (after ingest, scope 976): one row with `module_path` = `github.com/repomagic/eval/fixtures/cross-package-chain/internal/svc`, matching P13 `list_imports` output for the same file.

### Scope 977 query-store proof (shipped)

Scope 977 ships a **Query-stage read API** — not a new MCP tool:

- Neo4j read helper: [`src/repomagic/graph/queries.py`](../src/repomagic/graph/queries.py) (`query_import_rels`)
- Store query: [`src/repomagic/query/store.py`](../src/repomagic/query/store.py) (`query_imports_store`)
- Integration proof: [`tests/test_imports_store_proof.py`](../tests/test_imports_store_proof.py) (full ingest → graph query + Postgres `list_imports` parity)

A structure-family MCP tool over the same store API is **deferred** until an agent or harness consumer needs graph-backed import traversal. Postgres `list_imports` remains the inventory SoT for import facts.

**Join back to inventory (line span)**

```sql
SELECT d.extract_import_id, d.imported_path, d.alias, d.is_dot, d.is_blank,
       f.path, d.start_line, d.end_line
FROM inventory.import_decl d
JOIN inventory.file f ON f.id = d.file_id
WHERE d.extract_import_id = :import_id;
```

---

## Scope handoff (Shape Up)

| Scope | Work |
|-------|------|
| **975** | Design note + GRAPH_SCHEMA delta (this doc + [`GRAPH_SCHEMA.md`](./GRAPH_SCHEMA.md) + [`schema/graph/`](../schema/graph/)) |
| **976** | Neo4j `:IMPORTS` writers from ingest facts; extend `delete_repo_structure`; writer tests |
| **977** | Graph query proof — `query_imports_store` + integration tests on `cross-package-chain` (MCP tool deferred) |
| **978** | Docs closeout — DELIVERY_AND_GAPS, ARCHITECTURE, CHARTER pointers |

---

## Seeded scopes (Shape Up)

1. **P21 design note + GRAPH_SCHEMA delta** — this doc + schema/contract delta; appetite cuts recorded.
2. **Neo4j :IMPORTS writers from ingest facts** — write edges during ingest; writer tests.
3. **Graph query + MCP proof** — query or MCP surface proving traversal; integration tests.
4. **Docs closeout P21** — DELIVERY_AND_GAPS, ARCHITECTURE, CHARTER, GRAPH_SCHEMA pointers.

---

## Conveyor position

Post-P20 H1 conveyor: **P21 → P22 → P23**. Authoritative ordering: `uv run repomagic-shapeup next`.
