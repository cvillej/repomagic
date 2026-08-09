# Inventory schema

Postgres schema **`inventory`** holds product factual metadata for indexed source repos: repos, index runs, files, symbols, and import declarations.

- Shaping doc: [`docs/INVENTORY_SCHEMA.md`](../../docs/INVENTORY_SCHEMA.md)
- Reference DDL: [`reference.sql`](./reference.sql) (sketch source for Alembic)
- Application models: [`src/repomagic/inventory/models.py`](../../src/repomagic/inventory/models.py)
- Ingest writers: [`src/repomagic/inventory/writers.py`](../../src/repomagic/inventory/writers.py)
- Alembic migration: [`alembic/versions/003_inventory_schema.py`](../../alembic/versions/003_inventory_schema.py)
- Planning schema (separate): [`schema/shapeup/`](../shapeup/)

All tables follow **3NF** unless explicitly approved otherwise (see [`docs/AGENT_NOTES.md`](../../docs/AGENT_NOTES.md)).

Apply migrations from repo root:

```bash
uv run alembic upgrade head
```

Ingest writers landed in P5 scope 40; dual-store orchestration shipped in P5 scope 41 (`ingest_repo`); MCP handlers shipped in P5 scope 42 ([`src/repomagic/inventory/queries.py`](../../src/repomagic/inventory/queries.py)).
