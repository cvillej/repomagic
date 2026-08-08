# Shape Up project tracking

Local Postgres + Alembic schema `shapeup` + CLI for planning repomagic using [Basecamp Shape Up](https://basecamp.com/shapeup) concepts (horizons, cycles, pitches, bets, scopes, hill chart).

## Quick start

```bash
# 1. Configuration (required)
cp .env.example .env

# 2. Start Postgres (from repo root)
docker compose --env-file .env -f docker/compose.yml up -d

# 3. Python env
uv sync --extra dev

# 4. Migrate
uv run alembic upgrade head

# 5. Seed project plan (idempotent)
uv run repomagic-shapeup seed

# 6. Apply plan audit corrections (existing DBs; idempotent)
uv run repomagic-shapeup apply-audit

# 7. Check planning state
uv run repomagic-shapeup status
uv run repomagic-shapeup next
```

Configuration is loaded from `.env` only. See [CONFIGURATION.md](./CONFIGURATION.md).

## Horizons

| Code | Meaning |
|------|---------|
| H1 | Committed now |
| H2 | Shaped / next betting table |
| H3 | Strategic intent (not a backlog) |

## CLI overview

| Command | Purpose |
|---------|---------|
| `repomagic-shapeup cycle current` | Active cycle |
| `repomagic-shapeup cycle list` | All cycles |
| `repomagic-shapeup cycle set-phase --name … --phase building` | Set cycle phase |
| `repomagic-shapeup cycle activate --name …` | Building + activate STOPPED bets |
| `repomagic-shapeup status` | H1 in-flight bets and scopes |
| `repomagic-shapeup next` | Recommended next scopes |
| `repomagic-shapeup pitch list` | Pitches (optional `--horizon H1`) |
| `repomagic-shapeup pitch show P0` | Pitch detail |
| `repomagic-shapeup bet place --pitch P3 --cycle cycle-2` | Place a bet |
| `repomagic-shapeup bet ship --pitch P1` | Mark in-progress bet shipped |
| `repomagic-shapeup scope add --pitch P0 --name "..."` | Add scope to active bet |
| `repomagic-shapeup hill update --scope-id 1 --phase uphill` | Record hill movement |
| `repomagic-shapeup decision record ...` | Append decision log entry |
| `repomagic-shapeup seed` | Load repomagic plan (P0–P4) |
| `repomagic-shapeup apply-audit` | Apply plan audit corrections (idempotent) |

## Python API

```python
from repomagic.shapeup.db import session_scope
from repomagic.shapeup.service import ShapeUpService

with session_scope() as session:
    svc = ShapeUpService(session)
    summary = svc.status()
    next_items = svc.next_scopes()
```

## Conventions

See [AGENT_NOTES.md](./AGENT_NOTES.md) for schema layout, 3NF policy, and agent rules.

Schema reference: [`schema/shapeup/`](../schema/shapeup/).

## Cycle rhythm

Default: **6 weeks building + 2 weeks cool-down**. Adjust dates per row in `shapeup.cycle`.

## Seeded plan

After `seed`, the DB contains:

- **P0** — tracking substrate (shipped on `cycle-0-substrate`)
- **P1, P2** — eval suite + MVP doc (bet on `cycle-1-eval-mvp`)
- **P3, P4** — thin tracer + FastAPI pack (shaped pitches, not yet in active build cycle)
- **H2 / H3** — dual store and long-term vision pitches

Source of truth is the database, not markdown roadmaps.
