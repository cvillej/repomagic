# R3 path fidelity contract (P7 shipped)

## Purpose

Define the **Go R3 chi-sqlx Create path proof** for pitch **P7**. Shipped on `cycle-6-r3-path-fidelity` (scopes 75–77): layered fixture, in-memory MCP `path` hit+clean, and the same bar via Neo4j after ingest.

P6 shipped R2 wired + control path proof through Neo4j ([`tests/test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py)). P7 closes the remaining Go HTTP→DB suite pressure for **Create** on the chi-sqlx fixture.

## Shipped Create path

| Layer | Symbol / location |
|-------|-------------------|
| HTTP entry | `handler.Handler.Create` |
| Usecase | `usecase.bookUseCase.Create` |
| Repository | `repository.bookRepository.Create` |
| DB sink | `store.Store.InsertBook` (`QueryRowContext` sqlx insert) |

**Confident chain:** Create → Create → Create → sqlx insert sink (3 hops).

**Clean bar:** every hop is `CONFIDENT`; no `name_heuristic` on the path; no high-confidence edge to `entBookCreate` or author/ent false paths; interface wiring (`BookCreator` → usecase → repository) resolves without spurious unresolved notes.

| Proof | Test | Fixture |
|-------|------|---------|
| In-memory MCP `path` | [`test_chi_create_path_hit_clean`](../tests/test_mcp_path_tool.py) | [`eval/fixtures/chi-sqlx-slice/`](../eval/fixtures/chi-sqlx-slice/) |
| Neo4j after ingest | [`test_store_chi_create_path_hit_clean`](../tests/test_mcp_structure_store.py) | same fixture via `ingest_repo` |

Entry/sink **labels** for Chi handler + sqlx sink live in [`tests/test_chi_sqlx_labels.py`](../tests/test_chi_sqlx_labels.py); the path bar above is the product proof.

## Fixture (as-built)

[`eval/fixtures/chi-sqlx-slice/`](../eval/fixtures/chi-sqlx-slice/) models suite-shaped layering without pinning full go8:

| Layer | Status |
|-------|--------|
| HTTP entry | Chi `Handler.Create` |
| Usecase | `BookUseCase` interface + `bookUseCase` impl |
| Repository | `BookRepository` interface + `bookRepository` impl calling store |
| DB sink | `Store.InsertBook` / `QueryRowContext` |
| must_not pressure | `entBookCreate` stub in handler (not on Create path) |
| Get/Read | Shipped via P9 — see [P9_PATH_FIDELITY.md](./P9_PATH_FIDELITY.md) |

Wiring uses local interfaces (`BookCreator`, `BookWriter`) and `FieldBinding` resolution across handler → usecase → repository → store.

## Cuts / deferred

| Item | Disposition |
|------|-------------|
| Get/Read path (`r3-http-book-get-store`) | **Shipped** — P9; contract in [P9_PATH_FIDELITY.md](./P9_PATH_FIDELITY.md); product-proven on chi-sqlx-slice |
| Config-sink pack | **Shipped** — P10; see [P10_PATH_FIDELITY.md](./P10_PATH_FIDELITY.md) |
| Pinned full go8 smoke | **Cut** |
| R2 delete path case | **Shipped** — P9; see [P9_PATH_FIDELITY.md](./P9_PATH_FIDELITY.md) |
| R2 config path case | **Shipped** — P10; see [P10_PATH_FIDELITY.md](./P10_PATH_FIDELITY.md) |

Suite case `r3-http-resource-store` (pinned go8) is the labeled suite analogue for Create; product proof is on chi-sqlx-slice only. Full labeled-vs-proven matrix: [EVALUATION_CASES.md](./EVALUATION_CASES.md) § Labeled vs product-proven.

## Out of scope (P7 no-gos)

Barium; production Zoekt hardening; incremental/1000-repo; name-collision suite; R4/R5; eval harness at scale; FastAPI reopen.

## Done when (pitch P7 — complete)

- In-memory MCP `path` hit+clean for chi-sqlx Create→…→sqlx insert
- Same via Neo4j after `ingest_repo` on the fixture
- Get/Read shipped via P9 (see [P9_PATH_FIDELITY.md](./P9_PATH_FIDELITY.md))
- MVP/ARCHITECTURE cleared of “R3 labels only / cut from P6” language

## Related

- [EVALUATION_CASES.md](./EVALUATION_CASES.md) — suite YAML for R3 (`r3-http-resource-store`, `r3-http-book-get-store`)
- [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md) — Chi entry + sqlx sink heuristics
- [INGEST_CLI.md](./INGEST_CLI.md) — operator ingest (P6 shipped)
- [MVP.md](./MVP.md) — current H1 wedge
