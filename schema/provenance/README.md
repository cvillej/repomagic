# Postgres `provenance` schema (sketch)

Reference DDL for H2 scope 33: evidence and unresolved call-site records linked to Neo4j structural edges.

- Shaping doc: [docs/GRAPH_SCHEMA.md](../../docs/GRAPH_SCHEMA.md)
- Reference SQL: [`reference.sql`](./reference.sql)

This schema is **not** applied by Alembic in the sketch scope. It depends on `inventory` tables from [schema/inventory/](../inventory/).
