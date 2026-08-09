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
| `NEO4J_USER` | Neo4j Bolt user (set via `NEO4J_AUTH` on first container start) |
| `NEO4J_PASSWORD` | Neo4j password (local development) |
| `NEO4J_HTTP_PORT` | Host port mapped to Neo4j Browser (`7474` inside the container) |
| `NEO4J_BOLT_PORT` | Host port mapped to Neo4j Bolt (`7687` inside the container) |
| `NEO4J_HEAP_INITIAL_SIZE` | Neo4j JVM heap initial size |
| `NEO4J_HEAP_MAX_SIZE` | Neo4j JVM heap max size |
| `NEO4J_PAGECACHE_SIZE` | Neo4j page cache for on-disk graph store |
| `NEO4J_BOLT_URI` | Bolt URI for graph store clients (`bolt://localhost:…`) |
| `ZOEKT_HTTP_PORT` | Host port mapped to Zoekt webserver (`6070` inside the container) |
| `ZOEKT_URL` | Base URL for Zoekt JSON API (`http://localhost:…`) |
| `ZOEKT_INDEX_DIR` | Bind-mounted directory for Zoekt index shards (relative to `docker/compose.yml`) |

`DATABASE_URL` must match the other `POSTGRES_*` values. `NEO4J_BOLT_URI` must match `NEO4J_BOLT_PORT`. `ZOEKT_URL` must match `ZOEKT_HTTP_PORT`. Defaults are in [`.env.example`](.env.example).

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
uv run repomagic-shapeup hooks install
uv run repomagic-shapeup status
```

### 5. Verify configuration

```bash
uv run pytest tests/test_config.py -q
```

### 6. Index a repo and query via MCP

After infrastructure is up and migrations applied:

```bash
uv run repomagic-ingest eval/fixtures/same-file-chain
uv run repomagic-mcp
```

Use MCP tools `path`, `callers`, `callees`, `repo_info`, `list_files`, `find_symbol`, `search`, and `read_chunk` against the ingested checkout. See [docs/INGEST_CLI.md](docs/INGEST_CLI.md). Zoekt operator runbook (health, rebuild, HITL errors): [docs/P12_ZOEKT_HARDENING.md](docs/P12_ZOEKT_HARDENING.md).

### 7. Run evaluation suite

```bash
uv run repomagic-eval
```

Scores ready-for-scoring cases on product fixtures. See [docs/P11_EVAL_HARNESS.md](docs/P11_EVAL_HARNESS.md).

### 8. Dev harness improve loop

```bash
uv run repomagic-harness new-run --case ctrl-same-file-chain
# ... run Explorer → Querier → Evaluator → Supervisor roles ...
uv run repomagic-harness validate eval/harness/runs/<run_id>
```

Development-only Cursor workflow for improving the graph. See [docs/DEV_HARNESS_LOOP.md](docs/DEV_HARNESS_LOOP.md).

## Quick reference

```bash
cp .env.example .env
docker compose --env-file .env -f docker/compose.yml up -d
uv sync --extra dev
uv run alembic upgrade head
uv run repomagic-shapeup seed
uv run repomagic-shapeup hooks install
uv run repomagic-shapeup status
```
