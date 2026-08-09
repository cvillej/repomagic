# Neo4j :IMPORTS graph edges (P21)

## Purpose

Shape pitch **P21** — ship Neo4j `:IMPORTS` edges from existing extract/inventory facts so structure queries can traverse import relationships in the graph store. Builds on P13 inventory MCP extensions (Postgres facts only).

Related: [P13_INVENTORY_GRAPH_EXTENSIONS.md](./P13_INVENTORY_GRAPH_EXTENSIONS.md), [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md), [STAGE_IR.md](./STAGE_IR.md).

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

## Seeded scopes (Shape Up)

1. **P21 design note + GRAPH_SCHEMA delta** — this doc + schema/contract delta; appetite cuts recorded.
2. **Neo4j :IMPORTS writers from ingest facts** — write edges during ingest; writer tests.
3. **Graph query + MCP proof** — query or MCP surface proving traversal; integration tests.
4. **Docs closeout P21** — DELIVERY_AND_GAPS, ARCHITECTURE, CHARTER, GRAPH_SCHEMA pointers.

---

## Conveyor position

Post-P20 H1 conveyor: **P21 → P22 → P23**. Authoritative ordering: `uv run repomagic-shapeup next`.
