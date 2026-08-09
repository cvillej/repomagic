# Ingest CLI contract (P6 shaping)

## Purpose

Define the **operator-facing CLI** for indexing a local checkout into the dual store and Zoekt. Shipped in P6 scope 59 ([`src/repomagic/ingest/cli.py`](../src/repomagic/ingest/cli.py), `uv run repomagic-ingest`).

Dual-store ingest (`ingest_repo`) and Zoekt indexing (`index_repo`) exist as library calls today; MCP tools are query-only. This CLI closes the gap between “stores work in tests” and “operator can index a repo and query via MCP.”

## Command

```bash
uv run repomagic-ingest <repo>
```

| Argument | Required | Description |
|----------|----------|-------------|
| `repo` | yes | Local path to checkout **or** registered repo key understood by [`repomagic.repos.collect`](../src/repomagic/repos/collect.py) |

## Behavior

1. Load settings from `.env` via `get_settings()`.
2. Open Postgres + Neo4j sessions (same pattern as integration tests).
3. Call `ingest_repo(repo_key, repo_root=…, pg_session=…, neo4j_session=…)` — persists inventory + structure/provenance.
4. Call `zoekt.index.index_repo(repo_key, repo_root=…)` — indexes search corpus for MCP `search` / `read_chunk`. Skips docker when the checkout fingerprint is unchanged (summary: `zoekt: skipped (unchanged)`).
5. Print summary (repo id, index run id, file/symbol counts, Zoekt index path or skip status) on success.
6. Exit **0** on success; non-zero on validation, ingest, or Zoekt failure.

## Flags (v0)

| Flag | Default | Description |
|------|---------|-------------|
| `--repo-root` | inferred from `repo` when path | Override checkout root |
| `--remote-url` | none | Optional remote URL stored on `inventory.repo` |
| `--skip-zoekt` | false | Dual-store only (cuttable in build if Zoekt unavailable) |

No parallel config files; all connection strings from `.env` per [CONFIGURATION.md](./CONFIGURATION.md).

## Smoke recipe (README)

After `docker compose --env-file .env -f docker/compose.yml up -d` and `alembic upgrade head`:

```bash
uv run repomagic-ingest eval/fixtures/same-file-chain
uv run repomagic-mcp   # then path/callers/callees against ingested repo
```

## Dual-store path proof (P6 scope 60)

Automated tests must prove Neo4j-backed MCP matches in-memory expectations:

| Fixture | In-memory reference | Store test target |
|---------|---------------------|-------------------|
| `eval/fixtures/same-file-chain` | `test_store_path_hit_clean` | ingest → Neo4j MCP `path` hit+clean |
| `eval/fixtures/r2-slice` (wired) | `test_r2_wired_create_path_hit_clean` | ingest → Neo4j MCP create→InsertTask confident path |

**Follow-on (P7, shipped):** R3 chi-sqlx Create path proof — [`tests/test_mcp_path_tool.py`](../tests/test_mcp_path_tool.py), [`tests/test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py); fixture layered in [`eval/fixtures/chi-sqlx-slice/`](../eval/fixtures/chi-sqlx-slice/).

## Out of scope (P6 no-gos)

Barium; production Zoekt hardening; incremental/1000-repo; name-collision suite; R4/R5; config-sink pack; FastAPI reopen.

**Follow-on:** Zoekt operator hardening — [P12_ZOEKT_HARDENING.md](./P12_ZOEKT_HARDENING.md) (shipped). Cheap reindex / skip-if-unchanged — [P16_INCREMENTAL_ZOEKT.md](./P16_INCREMENTAL_ZOEKT.md) (shipped). Cross-repo search — [P17_ZOEKT_CROSS_REPO.md](./P17_ZOEKT_CROSS_REPO.md) (shipped). Commit-aware — [P20_ZOEKT_COMMIT_AWARE.md](./P20_ZOEKT_COMMIT_AWARE.md) (shipped).

## Related

- [`src/repomagic/ingest/orchestrate.py`](../src/repomagic/ingest/orchestrate.py) — dual-store ingest
- [`src/repomagic/zoekt/index.py`](../src/repomagic/zoekt/index.py) — Zoekt indexer
- [P12_ZOEKT_HARDENING.md](./P12_ZOEKT_HARDENING.md) — operator runbook + HITL error codes
- [P16_INCREMENTAL_ZOEKT.md](./P16_INCREMENTAL_ZOEKT.md) — cheap reindex + skip-if-unchanged (shipped)
- [MVP.md](./MVP.md) — current H1 wedge (P7 R3 path fidelity shipped)
- [R3_PATH_FIDELITY.md](./R3_PATH_FIDELITY.md) — P7 path-proof plan
- [EVALUATION_SUITE.md](./EVALUATION_SUITE.md) — suite scoring protocol
