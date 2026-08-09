# R3 path fidelity contract (P7 shaping)

## Purpose

Define the **Go R3 chi-sqlx path proof** for pitch **P7**. Shipped on `cycle-6-r3-path-fidelity` (scopes 75–77): layered fixture + in-memory and Neo4j Create path tests.

P6 shipped R2 wired + control path proof through Neo4j ([`tests/test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py)). R3 remains **labels only** today ([`tests/test_chi_sqlx_labels.py`](../tests/test_chi_sqlx_labels.py)).

## Problem

- Suite cases `r3-http-resource-store` and `r3-http-book-get-store` expect handler → usecase → repository → sqlx ([`docs/EVALUATION_CASES.md`](./EVALUATION_CASES.md)).
- Fixture [`eval/fixtures/chi-sqlx-slice/`](../eval/fixtures/chi-sqlx-slice/) is a **2-hop** handler→store slice; Create→InsertBook resolves in-memory but has **no automated path tests** and **no Neo4j ingest proof**.
- Charter path trust requires closing the remaining Go HTTP→DB suite pressure before config sinks, eval harness at scale, or multi-repo operability.

## Fixture deepen plan (P7 scope 2)

Extend `chi-sqlx-slice` toward suite shape without requiring pinned full go8 in this appetite:

| Layer | Today | Target |
|-------|-------|--------|
| HTTP entry | Chi `Handler.Create` | Keep |
| Usecase | absent | `BookUseCase.Create` (interface + impl) |
| Repository | absent (concrete `*store.Store`) | `bookRepository.Create` calling store |
| DB sink | `Store.InsertBook` / `QueryRowContext` | Keep as terminal sqlx sink |
| Get/Read | absent | Optional `Handler.Get` + usecase/repo read (cuttable) |
| must_not | absent | Optional ent stub for `must_not` pressure |

Wiring (`FieldBinding`) only if the deepened fixture introduces interface fields like go8.

## In-memory path proof (P7 scope 3)

Add tests mirroring R2 bar in [`tests/test_mcp_path_tool.py`](../tests/test_mcp_path_tool.py):

| Test | Entry | Expected confident chain | Clean bar |
|------|-------|--------------------------|-----------|
| `test_chi_create_path_hit_clean` | `Handler.Create` | Create → … → sqlx insert sink | No `name_heuristic` on path; no high-confidence ent/author false path |

Reference labels: [`tests/test_chi_sqlx_labels.py`](../tests/test_chi_sqlx_labels.py).

## Neo4j path proof (P7 scope 4)

Mirror P6 store pattern:

```text
ingest_repo("eval/fixtures/chi-sqlx-slice") → query_path_store / MCP path
```

| Test | Fixture | Bar |
|------|---------|-----|
| `test_store_chi_create_path_hit_clean` | chi-sqlx-slice (deepened) | Same hit+clean as in-memory |

Optionally `test_dual_store_ingest_chi_sqlx_slice` smoke if useful.

## Get path + cuts (P7 scope 5)

| Item | Default for P7 appetite |
|------|-------------------------|
| Get/Read path (`r3-http-book-get-store`) | **Cut** to later bet unless fixture deepen finishes early — record decision |
| Config-sink pack | **Cut** — separate pitch (P8 candidate) |
| Pinned full go8 smoke | **Cut** |
| R2 delete/config path cases | **Cut** |

## Out of scope (P7 no-gos)

Barium; production Zoekt hardening; incremental/1000-repo; name-collision suite; R4/R5; eval harness at scale; FastAPI reopen.

## Done when (pitch P7)

- In-memory MCP `path` hit+clean for chi-sqlx Create→…→sqlx insert
- Same via Neo4j after `ingest_repo` on the fixture
- Get/Read covered or explicitly cut with decision record
- MVP/ARCHITECTURE cleared of “R3 labels only / cut from P6” language

## Related

- [EVALUATION_CASES.md](./EVALUATION_CASES.md) — suite YAML for R3
- [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md) — Chi entry + sqlx sink heuristics
- [INGEST_CLI.md](./INGEST_CLI.md) — operator ingest (P6 shipped)
- [MVP.md](./MVP.md) — current H1 wedge
