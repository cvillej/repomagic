# Zoekt commit-aware search (P20)

## Purpose

Shape and ship pitch **P20** — commit/revision-aware Zoekt search and matching `read_chunk` so agents can search and read at a pinned git SHA without search↔read skew. Builds on P17 cross-repo search and P16 incremental indexing.

Related: [P17_ZOEKT_CROSS_REPO.md](./P17_ZOEKT_CROSS_REPO.md), [P16_INCREMENTAL_ZOEKT.md](./P16_INCREMENTAL_ZOEKT.md), [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md).

---

## Pitch (locked)

| Field | Value |
|-------|-------|
| Problem | Tree `zoekt-index` has no revision/commit; agents cannot search or read at a historical SHA. |
| Solution | `zoekt-git-index` for git checkouts; optional `revision` on MCP search/read; git-backed `read_chunk`. |
| Appetite | `big_batch` |
| Done when | Commit/revision-aware search + matching `read_chunk` shipped with tests and contract docs. |
| Rabbit holes | Replacing Zoekt; fake HEAD stamps without git index; search↔read revision skew. |
| No-gos | Cross-repo changes (P17); tree fingerprint rabbit holes (P16); path-tracer heuristics. |

---

## Surface locked in scope 1

| In | Out |
|----|-----|
| Optional `revision` on `SearchRequest`, `SearchHit`, `ReadChunkRequest` | Replacing Zoekt |
| Omitted `revision` → indexed revision (HEAD at index time for git repos) | HEAD meta stamps without git-backed index |
| Git checkouts indexed via `zoekt-git-index` | Cross-repo contract changes |
| `read_chunk` uses `git show` when revision in play | Path-tracer work |

### Contract fields

#### `SearchRequest.revision`

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `revision` | string \| omit | — | Git SHA or ref to search; omit for indexed revision |

#### `SearchHit.revision`

| Field | Required | Description |
|-------|----------|-------------|
| `revision` | no | Git revision for this hit — pass to `read_chunk` |

#### `ReadChunkRequest.revision`

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `revision` | string \| omit | — | Git SHA or ref to read; omit for indexed revision on git-backed repos |

### Error codes (new)

| Code | When |
|------|------|
| `revision_not_available` | `revision` requested on non-git repo or multi-repo search |
| `invalid_revision` | Git ref cannot be resolved |

---

## Indexer (scope 2)

- Git checkouts (`.git` present) → `zoekt-git-index` via `ghcr.io/sourcegraph/zoekt` Docker image.
- Tree checkouts without `.git` → existing `zoekt-index` path (P16 fingerprint unchanged).
- Metadata stores `index_mode`, `revision`, and `zoekt_name` (git index uses directory basename as Zoekt repo name).
- Skip reindex when stored git revision matches target.

---

## Query layer (scope 3)

- `build_zoekt_query` adds `branch:<revision>` when revision resolved.
- `query_search` populates `SearchHit.revision`.
- `query_read_chunk` reads via `git show` when revision in play.
- MCP `search` / `read_chunk` accept optional `revision`.

---

## Scope handoff (Shape Up)

| Scope | Work |
|-------|------|
| **970** | Design note + contract delta |
| **971** | Git-backed Zoekt indexer |
| **972** | Query layer + MCP wiring |
| **973** | Live revision-consistency proof |
| **974** | Docs closeout |

---

## Done when (P20)

- Contract + indexer + query/MCP + live proof + docs aligned.
- `bet ship --pitch P20`; conveyor updated in DELIVERY_AND_GAPS.
