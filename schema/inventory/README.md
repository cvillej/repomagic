# Inventory schema

Postgres schema **`inventory`** holds product factual metadata for indexed source repos: repos, index runs, files, symbols, and import declarations.

- Shaping doc: [`docs/INVENTORY_SCHEMA.md`](../../docs/INVENTORY_SCHEMA.md)
- Reference DDL: [`reference.sql`](./reference.sql) (sketch only — **not migrated yet**)
- Planning schema (separate): [`schema/shapeup/`](../shapeup/)

All tables follow **3NF** unless explicitly approved otherwise (see [`docs/AGENT_NOTES.md`](../../docs/AGENT_NOTES.md)).

Alembic migrations and application models land in a later H2 build scope — not scope 32.
