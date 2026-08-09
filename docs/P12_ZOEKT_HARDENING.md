# Zoekt operator hardening (P12)

## Purpose

Shape pitch **P12** — harden the local Zoekt operator path beyond the P5 demo so agents and operators can start, index, health-check, rebuild, and diagnose missing/stale/unavailable search with honest MCP errors (harness HITL).

Related: [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md), [INGEST_CLI.md](./INGEST_CLI.md), [CONFIGURATION.md](./CONFIGURATION.md), [DEV_HARNESS_LOOP.md](./DEV_HARNESS_LOOP.md).

---

## Appetite (locked)

| In | Out |
|----|-----|
| Operator runbook (compose, index dir, ingest, health, rebuild) | ~~Incremental indexing (P16)~~ → shipped [P16_INCREMENTAL_ZOEKT.md](./P16_INCREMENTAL_ZOEKT.md) |
| MCP `search` / `read_chunk` error codes for HITL | Cross-repo / commit-aware search (**P17**) |
| Light code for failure surfaces only | ~1000-repo scale benchmarks |
| Docs closeout: P12 vs P16/P17 | Barium; R4/R5; path-tracer heuristics |

---

## Operator runbook

### Prerequisites

1. Copy [`.env.example`](../.env.example) → `.env` at repo root (required; see [CONFIGURATION.md](./CONFIGURATION.md)).
2. Zoekt keys: `ZOEKT_HTTP_PORT`, `ZOEKT_URL`, `ZOEKT_INDEX_DIR` (default index dir resolves to repo-root `.zoekt-index`).

### Start Zoekt

From repo root:

```bash
docker compose --env-file .env -f docker/compose.yml up -d zoekt
# or full stack:
docker compose --env-file .env -f docker/compose.yml up -d
```

- Image: `ghcr.io/sourcegraph/zoekt` (`zoekt-webserver -index /data/index -rpc`)
- Host health: `curl -sf "$ZOEKT_URL/"` (default `http://localhost:16070/`)
- Container name: `repomagic-zoekt`

### Index a checkout

```bash
uv run repomagic-ingest eval/fixtures/same-file-chain
# Zoekt-only library path (same docker one-shot indexer):
# uses src/repomagic/zoekt/index.py → docker run … zoekt-index
```

- Shards land in `ZOEKT_INDEX_DIR` (shared with the webserver volume).
- Skip Zoekt: `uv run repomagic-ingest <repo> --skip-zoekt` (dual-store only).
- Per-repo refresh: re-run ingest (or `index_repo`) for that repo key after file changes — see [P16_INCREMENTAL_ZOEKT.md](./P16_INCREMENTAL_ZOEKT.md) (skip-if-unchanged when unchanged).

### Query

```bash
uv run repomagic-mcp
# tools: search, read_chunk (plus structure/inventory)
```

### Health / rebuild checklist

| Check | Expected |
|-------|----------|
| Compose zoekt healthy | `docker compose … ps` shows healthy / `curl -sf $ZOEKT_URL/` |
| Index dir writable | `.zoekt-index` (or configured path) exists after first index |
| Repo listed | MCP `search` with a known symbol returns `found=true` (possibly empty `hits`) |
| After code change | Re-run `repomagic-ingest <repo>` to refresh the Zoekt shard |
| Zoekt down | `search` returns `found=false`, `error=zoekt_unavailable` |
| Never indexed | `search` returns `found=false`, `error=not_indexed` |

### Failure → HITL

Harness Supervisor should open a Zoekt HITL ticket when MCP returns these `error` values (see [DEV_HARNESS_LOOP.md](./DEV_HARNESS_LOOP.md)):

| `error` | Meaning | Operator fix |
|---------|---------|--------------|
| `zoekt_unavailable` | Webserver not reachable | `docker compose … up -d zoekt`; check `ZOEKT_URL` |
| `not_indexed` | Checkout exists but Zoekt has no shard | `repomagic-ingest <repo>` |
| `repo_not_found` | Repo handle does not resolve on disk | Fix path / repo key |
| `zoekt_request_failed` | HTTP/API error talking to Zoekt | Check logs; rebuild index; restart zoekt |
| `file_not_found` | `read_chunk` path missing in checkout | Fix file path or re-ingest |

Template: [`eval/harness/templates/hitl_zoekt.json`](../eval/harness/templates/hitl_zoekt.json).

---

## Cuts (recorded)

- **P16** — ~~Incremental Zoekt indexing / multi-repo operability~~ → shipped [P16_INCREMENTAL_ZOEKT.md](./P16_INCREMENTAL_ZOEKT.md)
- **P17** — Cross-repo and commit-aware search

---

## Done when

- This doc + operator runbook exist and are linked from README / CONFIGURATION / INGEST
- MCP exposes distinguishable Zoekt failure codes with tests
- ARCHITECTURE / MVP / ZOEKT_MCP_CONTRACT point at P12 and P16 shipped; P17 deferred
- Shape Up: P12 scopes done; `next` leaves P12
