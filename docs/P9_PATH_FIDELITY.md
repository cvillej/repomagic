# P9 path fidelity contract (remaining HTTP→DB paths)

## Purpose

Shape pitch **P9** — prove the suite-ready cases that still lack automated MCP `path` hit+clean:

| Suite case | Product fixture | Status |
|------------|-----------------|--------|
| `r2-http-delete-task-db` | [`eval/fixtures/r2-slice/`](../eval/fixtures/r2-slice/) | Labeled; **not** product-proven |
| `r3-http-book-get-store` | [`eval/fixtures/chi-sqlx-slice/`](../eval/fixtures/chi-sqlx-slice/) | Labeled; Get/Read **absent** from fixture (P7 cut) |

P7 shipped R3 **Create** on chi-sqlx ([R3_PATH_FIDELITY.md](./R3_PATH_FIDELITY.md)). P6 shipped R2 **Create** + control through Neo4j. P9 closes the remaining Go HTTP→DB suite pressure for **Delete** (R2) and **Get/Read** (R3).

Related: [EVALUATION_CASES.md](./EVALUATION_CASES.md) § Labeled vs product-proven.

---

## R2 delete — target bar

Suite analogue: `r2-http-delete-task-db` (pinned todo-api). Product proof on r2-slice.

### Expected chain

| Layer | Symbol / location |
|-------|-------------------|
| HTTP entry | `TaskHandler.DeleteTask` |
| Service | `service.Task.Delete` |
| Repository | `postgresql.Task.Delete` |
| DB sink | `db.Queries.DeleteTask` (sqlc) |

**Confident chain:** DeleteTask → Delete → Delete → DeleteTask sink.

**Clean bar:** every hop `CONFIDENT`; no `name_heuristic` on the path; **must_not** high-confidence path that uses `InsertTask` / Create for delete; must_not ES-only delete claim.

| Proof | Planned test | Fixture |
|-------|--------------|---------|
| In-memory MCP `path` | `test_r2_wired_delete_path_hit_clean` in [`tests/test_mcp_path_tool.py`](../tests/test_mcp_path_tool.py) | r2-slice |
| Neo4j after ingest | `test_store_r2_wired_delete_path_hit_clean` in [`tests/test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py) | same via `ingest_repo` |

### Fixture gap (as of shaping)

| Piece | Status |
|-------|--------|
| Handler `DeleteTask` → `svc.Delete` | Present |
| `TaskRepository.Delete` + sqlc `Queries.DeleteTask` | Present |
| `service.Task.Delete` method | **Missing** — only `Create` is implemented in [`internal/service/task.go`](../eval/fixtures/r2-slice/internal/service/task.go) |
| Cmd / FieldBinding wiring for delete | Reuse Create wiring (`NewTask` + repo); no new DI pack |

**Build action:** add `Task.Delete` that delegates to `repo.Delete` (mirror `Create`). No OpenAPI regen required.

---

## R3 Get — target bar

Suite analogue: `r3-http-book-get-store` (pinned go8). Product proof on chi-sqlx-slice (not full go8).

### Expected chain

| Layer | Symbol / location |
|-------|-------------------|
| HTTP entry | `handler.Handler.Get` |
| Usecase | `usecase.bookUseCase.Read` (or `BookUseCase.Read`) |
| Repository | `repository.bookRepository.Read` |
| DB sink | `store.Store` sqlx read (`GetContext` / SelectBookByID-shaped) |

**Confident chain:** Get → Read → Read → sqlx read sink.

**Clean bar:** every hop `CONFIDENT`; no `name_heuristic` on the path; **must_not** high-confidence path that uses `InsertBook` / Create for this read; keep Create path green.

| Proof | Planned test | Fixture |
|-------|--------------|---------|
| In-memory MCP `path` | `test_chi_get_path_hit_clean` in [`tests/test_mcp_path_tool.py`](../tests/test_mcp_path_tool.py) | chi-sqlx-slice |
| Neo4j after ingest | `test_store_chi_get_path_hit_clean` in [`tests/test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py) | same via `ingest_repo` |

### Fixture gap (scope 95 — Get/Read shipped)

| Layer | Status |
|-------|--------|
| HTTP `Handler.Create` + Chi POST | Shipped (P7) |
| Usecase/repo Create → `InsertBook` | Shipped (P7) |
| `Handler.Get` | Shipped (P9 scope 95) |
| Usecase / repo `Read` | Shipped (P9 scope 95) |
| Store read sink (`SelectBookByID` / `GetContext`) | Shipped (P9 scope 95) |
| Chi `GET /api/v1/book/{bookID}` registration | Shipped (P9 scope 95) |

**Proofs shipped:** MCP `path` hit+clean in-memory + Neo4j (scopes 96–97). Suite matrix + deferred-list updates: scope 98.

---

## Cuts / no-gos (P9)

| Item | Disposition |
|------|-------------|
| Config-sink pack (`r1-config-settings`, `r2-config-db-open`) | **P10** |
| Pinned full go8 smoke | Out |
| Eval harness at scale | Out |
| Zoekt production / R4/R5 / barium / name-collision suite | Out |

---

## Scope order (Shape Up)

Shaping (this cycle, STOPPED bet — not `bet place`):

1. Write this contract
2. R2 delete fixture + proof plan (section above)
3. R3 Get fixture + proof plan (section above)
4. Betting-table ready — do not auto-activate

Build (after user activates P9):

5. R2 delete in-memory proof
6. R2 delete Neo4j proof
7. chi-sqlx Get/Read fixture deepen
8. R3 Get in-memory proof
9. R3 Get Neo4j proof
10. Suite matrix + MVP/ARCHITECTURE deferred-list updates
11. P9 done-when check → ship bet

---

## Done when (pitch P9)

- `r2-http-delete-task-db` analogue: in-memory + Neo4j hit+clean (or explicit cut with decision)
- `r3-http-book-get-store` analogue: in-memory + Neo4j hit+clean (or explicit cut with decision)
- [EVALUATION_CASES.md](./EVALUATION_CASES.md) product column updated; MVP/ARCHITECTURE deferred lists reflect P9

---

## Related

- [R3_PATH_FIDELITY.md](./R3_PATH_FIDELITY.md) — Create shipped; Get deferred here
- [EVALUATION_CASES.md](./EVALUATION_CASES.md) — suite YAML + labeled vs proven matrix
- [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md) — Chi / sqlc heuristics
- [MVP.md](./MVP.md) — H1 wedge

## Changelog

### 0.1.0

- P9 shaping: contract for R2 delete + R3 Get bars, fixture gaps, planned proofs, scope order.
