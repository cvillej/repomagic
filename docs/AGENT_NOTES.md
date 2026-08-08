# Agent Notes

Conventions for agents working in this repository.

## Configuration

**Always use `.env`; never rely on shell environment variables.**

| Rule | Detail |
|------|--------|
| Source of truth | Repository root [`.env`](../.env) (copy from [`.env.example`](../.env.example)) |
| Python | [`src/repomagic/config.py`](../src/repomagic/config.py) via `get_settings()` — loads `.env` only, not `os.environ` |
| Docker | `docker compose --env-file .env -f docker/compose.yml ...` from repo root |
| New variables | Add to `.env.example`, `Settings`, README setup table; never hardcode in code |
| Strategy doc | [CONFIGURATION.md](./CONFIGURATION.md) |

Cursor rule: [`.cursor/rules/configuration.mdc`](../.cursor/rules/configuration.mdc)

## Schema layout

All database schemas live under [`schema/<schema_name>/`](../schema/).

- Each subdirectory is named after the Postgres schema it represents.
- Schema-specific SQL, reference DDL, and notes go **inside** that directory (e.g. `schema/shapeup/README.md`).
- Alembic migrations live in [`alembic/versions/`](../alembic/versions/) but are tied to a schema via migration code.
- Do **not** place unrelated schemas in a flat `schema/` root.

## 3NF default

We use **Third Normal Form (3NF)** for relational schemas unless there is a documented, approved reason not to.

If you believe denormalization, document storage, graph-native modeling, or another approach is warranted:

1. **Stop** before implementing.
2. **Prompt the user** for explicit approval with a short rationale.
3. Record the decision in the `shapeup` decision log if approved.

## Shape Up project tracking

Product and project planning state lives in Postgres schema **`shapeup`**.

- Source of truth: the database, accessed via [`src/repomagic/shapeup/`](../src/repomagic/shapeup/) (library + CLI).
- Do not maintain parallel markdown roadmaps as authoritative state.
- See [SHAPEUP.md](./SHAPEUP.md) for compose, migrate, and CLI usage.

## Infrastructure

- Local Postgres: [`docker/compose.yml`](../docker/compose.yml)
- All connection settings: `.env` (see [CONFIGURATION.md](./CONFIGURATION.md))
