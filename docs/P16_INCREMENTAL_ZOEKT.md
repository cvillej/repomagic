# Incremental Zoekt indexing (P16 shipped)

## Purpose

Shape pitch **P16** — design and ship a **cheap reindex** path so ordinary file changes update Zoekt without a full multi-repo rebuild. **Shipped** on cycle `cycle-7-post-p7-backlog` (scopes 845–848).

Related: [P12_ZOEKT_HARDENING.md](./P12_ZOEKT_HARDENING.md), [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md), [INGEST_CLI.md](./INGEST_CLI.md), [CONFIGURATION.md](./CONFIGURATION.md).

---

## Pitch (locked)

| Field | Value |
|-------|-------|
| Problem | Operator Zoekt path fully rebuilds shards via one-shot `zoekt-index`; no incremental update on ordinary file changes toward multi-repo operability. |
| Solution | Cheap reindex/incremental path: per-repo shard refresh + skip-if-unchanged. |
| Appetite | `small_batch` |
| Done when | Ordinary file changes update Zoekt without full multi-repo rebuild, or explicit cut with decision. |
| Rabbit holes | Replacing Zoekt; second search stack; ~1000-repo benchmark theater. |
| No-gos | Cross-repo / commit-aware product features (**P17**); path-tracer heuristics. |

**Shipped:** per-repo fingerprint + skip-if-unchanged in [`src/repomagic/zoekt/index.py`](../src/repomagic/zoekt/index.py); ingest summary skip line; live proof [`tests/test_zoekt_incremental_proof.py`](../tests/test_zoekt_incremental_proof.py).

---

## Appetite (locked)

| In (846+) | Out (explicit cuts) |
|-----------|---------------------|
| Per-repo shard refresh only — never wipe whole `ZOEKT_INDEX_DIR` / never reindex sibling repos | File-level Zoekt `-delta` / switch to `zoekt-git-index` (git-only, rabbit hole) |
| Skip-if-unchanged before docker `zoekt-index` (tree fingerprint recorded beside shards) | Replacing Zoekt or adding a second search stack |
| Library + ingest surface: reindex one `repo_key` safely when files change | Cross-repo / commit-aware search (**P17**) |
| Proof that changing repo A leaves repo B's shard untouched and search still works | ~1000-repo benchmark theater |

**What “incremental” means in Repomagic:** cheap / multi-repo-safe reindex — not Zoekt delta indexing. We keep the existing `zoekt-index` docker path and add operability guarantees (skip unchanged, isolate per-repo updates).

---

## Implementation (shipped)

[`src/repomagic/zoekt/index.py`](../src/repomagic/zoekt/index.py) `index_repo()`:

1. Resolves checkout tree and stable Zoekt repo name (`zoekt_repo_name`).
2. Computes tree fingerprint (SHA-256 over sorted paths + contents; skips `.git/`, `.DS_Store`).
3. Compares to stored fingerprint at `{ZOEKT_INDEX_DIR}/.repomagic/{repo_name}.fingerprint.json`.
4. If unchanged → returns `IndexResult(skipped=True)` without docker.
5. Else runs docker `zoekt-index`, persists fingerprint, returns `IndexResult(skipped=False)`.

Operator trigger: `uv run repomagic-ingest <repo>` (or direct `index_repo` call). Summary prints `zoekt: skipped (unchanged)` when applicable.

Config (unchanged): `ZOEKT_HTTP_PORT`, `ZOEKT_URL`, `ZOEKT_INDEX_DIR` via `.env` / `get_settings()`.

```mermaid
flowchart LR
  change[File change in repo A]
  fp[Fingerprint vs last index]
  skip[Skip zoekt-index]
  idx[zoekt-index repo A only]
  shards[ZOEKT_INDEX_DIR]
  change --> fp
  fp -->|unchanged| skip
  fp -->|changed| idx
  idx --> shards
  shards -.->|repo B shards untouched| B[repo B search OK]
```

---

## Proof (shipped)

Live Zoekt integration test [`tests/test_zoekt_incremental_proof.py`](../tests/test_zoekt_incremental_proof.py): index temp copies of `same-file-chain` (A) and `cross-package-chain` (B); mutate A; reindex A only; B search stable; unchanged reindex skips docker.

Unit tests (mocked docker): [`tests/test_zoekt_index.py`](../tests/test_zoekt_index.py).

MCP contracts (`search`, `read_chunk`) unchanged; no new tools.

---

## Cuts (recorded)

- **Zoekt `-delta` / `zoekt-git-index`** — git-only, delta preconditions do not match path-based checkouts.
- **Second search stack** — out of appetite.
- **P17** — cross-repo / commit-aware search; separate pitch.
- **~1000-repo benchmarks** — theater.
- **Path-tracer heuristics** — pitch no-go.

---

## Scope handoff

| Scope | Work |
|-------|------|
| **845** | Lock cheap reindex design + non-goals (shipped) |
| **846** | Implement fingerprint + skip + per-repo isolation in `index.py` / ingest (shipped) |
| **847** | Proof tests (shipped: [`tests/test_zoekt_incremental_proof.py`](../tests/test_zoekt_incremental_proof.py)) |
| **848** | Docs closeout: INGEST / ZOEKT / ARCHITECTURE pointers (shipped) |

---

## Done when (P16)

- Ordinary file changes update Zoekt without full multi-repo rebuild (per-repo refresh + skip-if-unchanged).
- Proof tests green; docs aligned (INGEST, ZOEKT_MCP_CONTRACT, ARCHITECTURE, DELIVERY, MVP, CHARTER).
- Shape Up: P16 bet shipped; `next` advances to **P17**.
