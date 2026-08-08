# repomagic

High-fidelity program graph for path tracing.

## Documentation

- [Project docs](docs/README.md)
- [Configuration](docs/CONFIGURATION.md)
- [Shape Up tracking](docs/SHAPEUP.md)
- [Agent conventions](docs/AGENT_NOTES.md)

## Setup

Configuration is loaded from a **`.env` file at the repository root** only. Shell environment variables are not used. See [docs/CONFIGURATION.md](docs/CONFIGURATION.md) for the full strategy.

### 1. Create `.env`

```bash
cp .env.example .env
```

Edit `.env` if you need non-default values (for example a different host port).

### 2. Environment variables

| Variable | Description |
|----------|-------------|
| `POSTGRES_USER` | Postgres superuser created on first container start |
| `POSTGRES_PASSWORD` | Postgres password (local development) |
| `POSTGRES_DB` | Database name |
| `POSTGRES_PORT` | Host port mapped to container Postgres (`5432` inside the container) |
| `DATABASE_URL` | SQLAlchemy URL for Python, Alembic, and CLI (`postgresql+psycopg://...`) |

`DATABASE_URL` must match the other `POSTGRES_*` values. Defaults are in [`.env.example`](.env.example).

### 3. Start infrastructure

Run from the repository root so Compose reads `.env`:

```bash
docker compose --env-file .env -f docker/compose.yml up -d
```

### 4. Python environment

```bash
uv sync --extra dev
uv run alembic upgrade head
uv run repomagic-shapeup seed
uv run repomagic-shapeup status
```

### 5. Verify configuration

```bash
uv run pytest tests/test_config.py -q
```

## Quick reference

```bash
cp .env.example .env
docker compose --env-file .env -f docker/compose.yml up -d
uv sync --extra dev
uv run alembic upgrade head
uv run repomagic-shapeup seed
uv run repomagic-shapeup status
```
