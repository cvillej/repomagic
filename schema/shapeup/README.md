# Shape Up schema

Postgres schema `shapeup` holds project planning state (horizons, cycles, pitches, bets, scopes, hill updates, decisions).

- Migrations: [`alembic/versions/`](../../alembic/versions/)
- Application models: [`src/repomagic/shapeup/models.py`](../../src/repomagic/shapeup/models.py)
- Planning module: [`src/repomagic/shapeup/`](../../src/repomagic/shapeup/)

All tables in this schema follow **3NF** unless explicitly approved otherwise (see [`docs/AGENT_NOTES.md`](../../docs/AGENT_NOTES.md)).
