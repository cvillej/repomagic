# P10 path fidelity contract (config-sink pack)

## Purpose

Shape pitch **P10** — shipped on `cycle-7-post-p7-backlog` (scopes 100–112): prove suite-ready config paths with automated MCP `path` hit+clean in-memory and via Neo4j.

| Suite case | Product fixture | Status |
|------------|-----------------|--------|
| `r2-config-db-open` | [`eval/fixtures/r2-slice/`](../eval/fixtures/r2-slice/) | **Proven** (scopes 106–110) |
| `r1-config-settings` | [`eval/fixtures/r1-fastapi-slice/`](../eval/fixtures/r1-fastapi-slice/) | **Proven** (scopes 107–111) |

P9 shipped remaining Go HTTP→DB Create/Delete/Get paths ([P9_PATH_FIDELITY.md](./P9_PATH_FIDELITY.md)). P10 closes config-sink Extract heuristics and product proofs for startup config→DB open (R2) and Settings consumers (R1).

Related: [EVALUATION_CASES.md](./EVALUATION_CASES.md) § Labeled vs product-proven; [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md) § config heuristics.

---

## R2 config→DB open — target bar

Suite analogue: `r2-config-db-open` (pinned todo-api). Product proof on r2-slice.

### Expected chain

| Layer | Symbol / location |
|-------|-------------------|
| Startup entry | `main.run` |
| Config load | `envvar.Load` |
| Config read | `envvar.Configuration.Get` (DATABASE_* keys) |
| DB open helper | `internal.NewPostgreSQL` |
| DB open sink | `pgxpool.New` / `pool.Ping` |

**Confident chain:** run → Load → NewPostgreSQL → Get (config sink) → pgxpool.New / Ping (db sink).

**Clean bar:** every hop `CONFIDENT`; no `name_heuristic` on the path; **must_not** claim DB opens without config reads (no direct pgxpool from run skipping Get).

| Proof | Planned test | Fixture |
|-------|--------------|---------|
| In-memory MCP `path` (config) | `test_r2_config_path_hit_clean` in [`tests/test_mcp_path_tool.py`](../tests/test_mcp_path_tool.py) | r2-slice |
| In-memory MCP `path` (db open) | `test_r2_config_db_open_path_hit_clean` in [`tests/test_mcp_path_tool.py`](../tests/test_mcp_path_tool.py) | r2-slice |
| Neo4j after ingest | `test_store_r2_config_path_hit_clean`, `test_store_r2_config_db_open_path_hit_clean` in [`tests/test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py) | same via `ingest_repo` |

### Fixture (as-built)

| Piece | Status |
|-------|--------|
| `internal/envvar` Load / Configuration / Get | Shipped (scope 106) |
| `cmd/internal/postgresql.go` NewPostgreSQL | Shipped (scope 106) |
| `main.run` wiring Load → NewPostgreSQL | Shipped (scope 106) |
| pgxpool.New + Ping in fixture | Shipped (scope 106) |

**Proofs shipped:** MCP `path` hit+clean in-memory + Neo4j (scopes 108–110).

---

## R1 Settings — target bar

Suite analogue: `r1-config-settings` (pinned full-stack-fastapi-template). Product proof on r1-fastapi-slice.

### Expected chain

| Layer | Symbol / location |
|-------|-------------------|
| Settings definition | `app.core.config.Settings` + module `settings = Settings()` |
| Consumer (login) | `login_access_token` reads `settings.ACCESS_TOKEN_EXPIRE_MINUTES` |
| Consumer (db, optional) | `app.core.db` reads `settings.SQLALCHEMY_DATABASE_URI` |

**Confident chain:** login_access_token → config sink at settings field read (suite allows partial: Settings + ≥1 consumer).

**Clean bar:** every hop `CONFIDENT`; no `name_heuristic`; **must_not** claim settings unused by API paths.

| Proof | Planned test | Fixture |
|-------|--------------|---------|
| Label | config sink on login handler | [`tests/test_r1_fastapi_labels.py`](../tests/test_r1_fastapi_labels.py) |
| In-memory MCP `path` | `test_r1_config_path_hit_clean` in [`tests/test_mcp_path_tool.py`](../tests/test_mcp_path_tool.py) | r1-fastapi-slice |
| Neo4j after ingest | `test_store_r1_config_path_hit_clean` in [`tests/test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py) | same via `ingest_repo` |

### Fixture (as-built)

| Piece | Status |
|-------|--------|
| `backend/app/core/config.py` Settings | Shipped (scope 107) |
| Login reads `settings.ACCESS_TOKEN_EXPIRE_MINUTES` | Shipped (scope 107) |
| `backend/app/core/db.py` engine URI consumer | Shipped (scope 107) |

**Proofs shipped:** label + MCP `path` hit+clean in-memory + Neo4j (scopes 110–111).

---

## Extract heuristics (this pack)

| Heuristic id | Language | Kind | Pattern |
|--------------|----------|------|---------|
| `os_getenv` | Go | config | `os.Getenv`, `os.LookupEnv` |
| `env_config_get` | Go | config | `.Get(` on config wrapper |
| `pgx_pool_open` | Go | db | `pgxpool.New`, `pool.Ping`, `pgx.Connect` |
| `settings_field_read` | Python | config | `settings.<FIELD>` attribute read |

See [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md) for product tables.

---

## Cuts / no-gos (P10)

| Item | Disposition |
|------|-------------|
| Full pinned R1/R2 repos | Out |
| Production config frameworks beyond suite pressure | Out |
| Numeric confidence overhaul | Out |
| Eval harness at scale / Zoekt / R4–R5 / barium | Out |

---

## Scope order (Shape Up)

1. Write this contract
2. R2 config fixture + proof plan (section above)
3. R1 Settings fixture + proof plan (section above)
4. ENTRY_SINK heuristic table update
5. Go config + pool-open Extract
6. Python Settings/config Extract
7. Deepen r2-slice
8. Deepen r1-fastapi-slice
9. R2 config path in-memory proof
10. R2 config Neo4j proof
11. R1 config path in-memory + Neo4j proof
12. Suite matrix + MVP/ARCHITECTURE deferred-list updates
13. P10 done-when check → ship bet

---

## Done when (pitch P10 — complete)

- `r2-config-db-open` analogue: fixture depth + label/path proofs ✓
- `r1-config-settings` analogue: fixture depth + label/path proofs ✓
- [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md) product tables match implemented heuristic IDs ✓

---

## Related

- [P9_PATH_FIDELITY.md](./P9_PATH_FIDELITY.md) — HTTP→DB paths shipped
- [EVALUATION_CASES.md](./EVALUATION_CASES.md) — suite YAML + labeled vs proven matrix
- [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md) — config / db heuristic tables
- [MVP.md](./MVP.md) — H1 wedge

## Changelog

### 0.2.0

- P10 shipped: R1 Settings + R2 config→DB open in-memory + Neo4j hit+clean; Extract heuristics + suite matrix; done-when verified (scope 112).

### 0.1.0

- P10 shaping: contract for R2 config→DB open + R1 Settings bars, fixture gaps, planned proofs, scope order.
