# Zoekt cross-repo search (P17 shipped)

## Purpose

Shape pitch **P17** — extend Zoekt MCP search so agents can query **multiple indexed repos in one call**. **Shipped** on cycle `cycle-7-post-p7-backlog` (scopes 849, 967–969).

Related: [P16_INCREMENTAL_ZOEKT.md](./P16_INCREMENTAL_ZOEKT.md), [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md), [P12_ZOEKT_HARDENING.md](./P12_ZOEKT_HARDENING.md).

---

## Pitch (locked)

| Field | Value |
|-------|-------|
| Problem | MCP search is single-repo (`repo:…$` pin); suite/operator pressure needs cross-repo search. |
| Solution | Extend Zoekt MCP contract and query layer for multi-repo search. |
| Appetite | `small_batch` |
| Done when | Cross-repo search shipped with tests and contract docs, or explicit cut. |
| Rabbit holes | Replacing Zoekt. |
| No-gos | Incremental indexing (P16); path-tracer heuristics. |

**Shipped:** `SearchRequest.repos` + `SearchHit.repo` in [`src/repomagic/mcp/zoekt_contract.py`](../src/repomagic/mcp/zoekt_contract.py); multi-repo query layer in [`src/repomagic/zoekt/queries.py`](../src/repomagic/zoekt/queries.py); MCP `search` accepts `repos`; live proof [`tests/test_zoekt_cross_repo_proof.py`](../tests/test_zoekt_cross_repo_proof.py).

---

## Surface locked in scope 849

| In | Out (cut for P17) |
|----|-------------------|
| `SearchRequest`: exactly one of `repo` (single) or `repos` (list, min 1) | `commit` / `revision` on request |
| `SearchHit.repo` — repo handle for each hit (for `read_chunk`) | Index meta revision/SHA |
| Back-compat: existing single-`repo` callers unchanged | `zoekt-git-index` / branch filters |
| Strict errors: any unresolved or unindexed repo in `repos` → fail whole call | “Search all indexed” with no repo list |
| `read_chunk` unchanged (single `repo`; use `SearchHit.repo`) | Git-backed `read_chunk` at historical revision |

**Why commit-aware is cut:** indexing uses tree `zoekt-index` on working checkouts (P16); no searchable commit history without a new indexer path and git-backed reads — deferred pitch **P20** (H2).

---

## Contract fields (849)

### `SearchRequest`

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `repo` | string \| omit | — | Single-repo handle (mutually exclusive with `repos`) |
| `repos` | string[] \| omit | — | Multi-repo handles (mutually exclusive with `repo`) |
| `query` | string | required | Zoekt-style query string |
| `limit` | integer | `50` | Maximum hits returned |
| `case_sensitive` | boolean | `false` | Case-sensitive literal matching |

**Validation:** exactly one of non-empty `repo` or non-empty `repos`; reject both or neither.

### `SearchHit`

| Field | Required | Description |
|-------|----------|-------------|
| `repo` | yes | Repo handle for this hit — pass to `read_chunk` |
| `location` | yes | File path + line span |
| `snippet` | yes | Matching line or short context |
| `score` | no | Zoekt relevance when available |

---

## Scope handoff (Shape Up)

| Scope | Work |
|-------|------|
| **849** | Zoekt contract delta for cross-repo/commit-aware (shipped) |
| **967** | Multi-repo query layer + MCP wiring (shipped) |
| **968** | Integration proofs (shipped: [`tests/test_zoekt_cross_repo_proof.py`](../tests/test_zoekt_cross_repo_proof.py)) |
| **969** | Docs closeout: ARCHITECTURE / MVP / CHARTER / DELIVERY_AND_GAPS / ZOEKT (shipped) |

**Cut from P17:** commit/revision meta, `zoekt-git-index`, git-backed `read_chunk` → deferred pitch **P20** (H2, not on H1 conveyor until betting table).

---

## Query layer (shipped)

Zoekt natively supports `(repo:a$ or repo:b$)`. P16 already indexes multiple shards in one `ZOEKT_INDEX_DIR`; P17 removes the product-level single-repo pin in [`queries.py`](../src/repomagic/zoekt/queries.py) `build_zoekt_query`.

Live integration proof: [`tests/test_zoekt_cross_repo_proof.py`](../tests/test_zoekt_cross_repo_proof.py) (soft-skips when Zoekt is unavailable; same two-fixture pattern as P16).

---

## Done when (P17)

- Cross-repo search shipped: contract + query layer + MCP wiring + live two-fixture proof.
- Docs aligned (P17 shaping doc, ARCHITECTURE, MVP, CHARTER, DELIVERY_AND_GAPS, ZOEKT_MCP_CONTRACT, INGEST_CLI pointer).
- Shape Up: P17 bet shipped; H1 conveyor complete; `next` → idle. Commit-aware search remains **P20** (H2).
