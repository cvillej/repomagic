# Incremental Zoekt indexing (P16)

## Purpose

Shape pitch **P16** — design and ship a **cheap reindex** path so ordinary file changes update Zoekt without a full multi-repo rebuild. This note locks the approach for scopes 846–848; implementation and proof tests follow in those scopes.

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

## Current baseline (v0)

Today [`src/repomagic/zoekt/index.py`](../src/repomagic/zoekt/index.py) `index_repo()`:

1. Resolves checkout tree and stable Zoekt repo name (`zoekt_repo_name`).
2. Writes ephemeral repo meta JSON (`Name`, `file://` URL).
3. Runs one-shot docker `zoekt-index` with checkout mounted read-only and `ZOEKT_INDEX_DIR` mounted as `/data/index`.
4. Replaces that repo's shard(s) in the shared index dir.

Operator trigger: `uv run repomagic-ingest <repo>` (or direct `index_repo` call). See [P12_ZOEKT_HARDENING.md](./P12_ZOEKT_HARDENING.md) runbook — v0 is full shard replace per repo on every call; no skip-if-unchanged; no documented multi-repo isolation contract.

Config (unchanged): `ZOEKT_HTTP_PORT`, `ZOEKT_URL`, `ZOEKT_INDEX_DIR` via `.env` / `get_settings()`.

---

## Chosen approach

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

### 1. Per-repo shard refresh

- Reindex **one** `repo_key` at a time; never delete or rebuild the entire index dir.
- Zoekt already replaces shards for the indexed repo name; scope 846 must preserve sibling-repo shards and document that guarantee.
- Multi-repo operability: index repos A, B, C independently; updating A must not require re-running ingest on B or C.

### 2. Skip-if-unchanged

Before launching docker `zoekt-index`, compute a **tree fingerprint** of the checkout (content hash over indexed file paths + contents, respecting sensible ignore rules consistent with Zoekt's view).

- Store fingerprint per repo under `ZOEKT_INDEX_DIR` (e.g. `.repomagic/<repo_name>.fingerprint.json` — exact path is an 846 implementation detail).
- If fingerprint matches last successful index for that repo → skip docker (return same repo name; ingest summary should indicate skipped).
- If fingerprint differs or no prior record → run `zoekt-index` as today, then persist new fingerprint.

No new `.env` keys for 846; fingerprint state lives under the configured index dir.

### 3. Operator surface

- **Ingest remains the trigger** ([INGEST_CLI.md](./INGEST_CLI.md)): `repomagic-ingest <repo>` calls `index_repo` after dual-store ingest.
- Re-ingest of one repo after a file edit refreshes only that repo's Zoekt shard.
- `--skip-zoekt` unchanged (dual-store only).

---

## Target surfaces for scope 846 (design only)

| Surface | Change |
|---------|--------|
| [`src/repomagic/zoekt/index.py`](../src/repomagic/zoekt/index.py) | Fingerprint compute + compare; skip docker when unchanged; persist fingerprint after successful index. Keep `ZOEKT_IMAGE`, existing meta write, docker invocation. |
| [`src/repomagic/ingest/cli.py`](../src/repomagic/ingest/cli.py) | Surface skip vs indexed in summary output (if not already visible). |
| Tests (847) | See proof plan below — not in 846 design note scope. |

MCP contracts (`search`, `read_chunk`) unchanged for P16; no new tools.

---

## Proof plan for scope 847

Automated proof of update-without-full-rebuild (or honest cut):

| Step | Assert |
|------|--------|
| 1 | Index fixture repos **A** and **B** (two distinct `eval/fixtures/*` checkouts). |
| 2 | MCP `search` returns expected hits for symbols in both A and B. |
| 3 | Mutate a searchable string in repo A only (test fixture or temp copy). |
| 4 | Re-run `index_repo` / ingest for A only. |
| 5 | A search reflects the mutation; B search unchanged (same hits, `repo_is_indexed` still true). |
| 6 | Re-run ingest for A **without** further edits → skip path (no docker / fingerprint match); B still stable. |

Fixtures: reuse existing small fixtures (e.g. `same-file-chain` + another minimal fixture) or add a dedicated two-repo test harness — 847 chooses concrete paths.

---

## Cuts (recorded)

- **Zoekt `-delta` / `zoekt-git-index`** — git-only, delta preconditions (branch set, shard count, submodule limits) do not match Repomagic's path-based checkouts; rabbit hole for `small_batch`.
- **Second search stack** — out of appetite.
- **P17** — cross-repo / commit-aware search; separate pitch.
- **~1000-repo benchmarks** — theater; not required for done-when.
- **Path-tracer heuristics** — pitch no-go.

---

## Scope handoff

| Scope | Work |
|-------|------|
| **845** (this note) | Lock cheap reindex design + non-goals |
| **846** | Implement fingerprint + skip + per-repo isolation in `index.py` / ingest (shipped) |
| **847** | Proof tests per table above (shipped: [`tests/test_zoekt_incremental_proof.py`](../tests/test_zoekt_incremental_proof.py)) |
| **848** | Docs closeout: INGEST / ZOEKT_MCP_CONTRACT / ARCHITECTURE pointers; ship or cut with decision |

---

## Done when (845)

- This design note exists and locks the approach for 846–848.
- Linked from [docs/README.md](./README.md) product table.
