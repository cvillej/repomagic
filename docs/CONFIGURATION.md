# Configuration

How repomagic loads settings across Python, Docker, and future components.

## Strategy

We follow the [Twelve-Factor App](https://12factor.net/config) principle that **config belongs in the environment**, but for this repo we standardize on a **single `.env` file at the repository root** as the only configuration source for local development and agent runs.

| Layer | Approach |
|-------|----------|
| **Contract** | [`.env.example`](../.env.example) — committed template; every variable documented |
| **Local values** | [`.env`](../.env) — gitignored; **required** before running tools |
| **Python** | [`src/repomagic/config.py`](../src/repomagic/config.py) — `pydantic-settings` typed model; reads `.env` only |
| **Docker Compose** | [`docker/compose.yml`](../docker/compose.yml) — `${VAR}` substitution from `.env` via `--env-file .env` |
| **Future languages** | Same `.env` keys; use that ecosystem's dotenv loader (Node `dotenv`, Go `godotenv`, Rust `dotenvy`, etc.) |

### Why not shell exports?

Shell environment variables are invisible in docs, differ per machine, and are easy for agents to forget. A required `.env` file gives reproducible runs and a single place to audit configuration.

### Why pydantic-settings (not raw `os.environ`)?

Industry practice for Python services (FastAPI, modern CLI tools) is a typed `BaseSettings` class that:

- Validates types and required keys at startup (fail fast)
- Documents fields in code
- Supports explicit source ordering

We customize sources to **exclude `os.environ`**, so exported shell variables do not override `.env`. Tests may pass explicit overrides via `Settings(...)` / `load_settings(env_file=...)`.

### Production note

For future production deploys, secrets should come from the platform (Docker/Kubernetes secrets, cloud secret managers) mapped into environment variables or files at deploy time—not committed `.env` files. The same **variable names** in `.env.example` remain the contract; only the injection mechanism changes.

## Required variables

| Variable | Used by | Description |
|----------|---------|-------------|
| `POSTGRES_USER` | Docker, docs | Postgres superuser |
| `POSTGRES_PASSWORD` | Docker | Postgres password (local dev) |
| `POSTGRES_DB` | Docker | Database name |
| `POSTGRES_PORT` | Docker | Host port mapped to container 5432 |
| `DATABASE_URL` | Python, Alembic, CLI | SQLAlchemy connection URL |
| `NEO4J_USER` | Docker | Neo4j Bolt user (`NEO4J_AUTH`) |
| `NEO4J_PASSWORD` | Docker | Neo4j password (local dev) |
| `NEO4J_HTTP_PORT` | Docker | Host port mapped to Neo4j Browser (`7474`) |
| `NEO4J_BOLT_PORT` | Docker | Host port mapped to Neo4j Bolt (`7687`) |
| `NEO4J_HEAP_INITIAL_SIZE` | Docker | Neo4j JVM heap initial size |
| `NEO4J_HEAP_MAX_SIZE` | Docker | Neo4j JVM heap max size |
| `NEO4J_PAGECACHE_SIZE` | Docker | Neo4j page cache (multi-repo graph store) |
| `NEO4J_BOLT_URI` | Graph layer | Bolt URI for structure store clients |
| `ZOEKT_HTTP_PORT` | Docker | Host port mapped to Zoekt webserver (`6070`) |
| `ZOEKT_URL` | Zoekt client, MCP | Base URL for Zoekt JSON API (`/api/search`) |
| `ZOEKT_INDEX_DIR` | Docker, index helper | Bind-mounted directory for Zoekt index shards |

Zoekt operator path (start, index, health, rebuild, HITL errors): [P12_ZOEKT_HARDENING.md](./P12_ZOEKT_HARDENING.md).

See [`.env.example`](../.env.example) for defaults and comments.

## Setup

```bash
cp .env.example .env
# edit .env if needed

docker compose --env-file .env -f docker/compose.yml up -d
uv sync --extra dev
uv run alembic upgrade head
```

## Python usage

```python
from repomagic.config import get_settings

settings = get_settings()
print(settings.database_url)
```

## Adding a new variable

1. Add to `.env.example` with a comment.
2. Add a typed field to `Settings` in `src/repomagic/config.py`.
3. Document in [README.md](../README.md) setup table.
4. If used by Docker, reference `${VAR}` in `docker/compose.yml`.
5. Do **not** read `os.environ` directly in application code.

## Agent rules

See [AGENT_NOTES.md](./AGENT_NOTES.md) and [`.cursor/rules/configuration.mdc`](../.cursor/rules/configuration.mdc).
