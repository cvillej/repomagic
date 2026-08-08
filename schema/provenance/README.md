# Postgres `provenance` schema

Postgres schema **`provenance`** holds evidence and unresolved call-site records linked to Neo4j structural edges.

- Shaping doc: [`docs/GRAPH_SCHEMA.md`](../../docs/GRAPH_SCHEMA.md)
- Reference DDL: [`reference.sql`](./reference.sql) (sketch source for Alembic)
- Application models: [`src/repomagic/provenance/models.py`](../../src/repomagic/provenance/models.py)
- Alembic migration: [`alembic/versions/004_provenance_schema.py`](../../alembic/versions/004_provenance_schema.py)
- Depends on: [`schema/inventory/`](../inventory/)

All tables follow **3NF** unless explicitly approved otherwise (see [`docs/AGENT_NOTES.md`](../../docs/AGENT_NOTES.md)).

Apply migrations from repo root:

```bash
uv run alembic upgrade head
```

Neo4j structure writers landed in P5 scope 39 (test-only callers); dual-store orchestration lands in P5 scope 41; Neo4j-backed structure MCP cutover in scope 45.
