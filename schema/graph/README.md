# Neo4j graph store (sketch)

Reference Cypher for H2 scope 33: property-graph constraints and indexes for the structure store.

- Shaping doc: [docs/GRAPH_SCHEMA.md](../../docs/GRAPH_SCHEMA.md)
- Constraints: [`constraints.cypher`](./constraints.cypher)
- Indexes: [`indexes.cypher`](./indexes.cypher)

Run against a local Neo4j instance (see [docker/compose.yml](../../docker/compose.yml)). Product code applies these files idempotently via [`src/repomagic/graph/schema.py`](../../src/repomagic/graph/schema.py) (`apply_graph_schema`). Structure writers shipped in P5 scope 39; ingest orchestration shipped in scope 41; Neo4j MCP cutover shipped in scope 45.
