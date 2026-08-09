# Entry and Sink Discovery — v0 Model

## Purpose

Define how **entry points** and **sinks** are discovered, classified, and labeled in v0 of the thin path tracer. Discovery model shaped in P3 scope 17; Go label wiring shipped in scope 20 ([`src/repomagic/stages/go/labels.py`](../src/repomagic/stages/go/labels.py)); Python/FastAPI labels shipped in P4 ([`src/repomagic/stages/python/labels.py`](../src/repomagic/stages/python/labels.py)); Java/Spring labels shipped in P18 ([`src/repomagic/stages/java/labels.py`](../src/repomagic/stages/java/labels.py)); TypeScript/Express labels shipped in P19 ([`src/repomagic/stages/typescript/labels.py`](../src/repomagic/stages/typescript/labels.py)).

**Heuristic tables below distinguish:**

| Label | Meaning |
|-------|---------|
| **Shipped (product Extract)** | Emitted today by `apply_entry_sink_labels` during Extract |
| **Planned-not-v0** | Shaped id retained for future work; not emitted by product Extract today |
| **Cut / deferred** | Intentionally not in v0 product Extract (separate pitch) |
| **Harness-only** | Injected during eval scoring; never product runtime |

Proof tests: [`tests/test_r2_entry_sink_labels.py`](../tests/test_r2_entry_sink_labels.py), [`tests/test_chi_sqlx_labels.py`](../tests/test_chi_sqlx_labels.py), [`tests/test_r1_fastapi_labels.py`](../tests/test_r1_fastapi_labels.py), [`tests/test_spring_entry_sink_labels.py`](../tests/test_spring_entry_sink_labels.py), [`tests/test_express_entry_sink_labels.py`](../tests/test_express_entry_sink_labels.py).

Related docs: [MVP.md](./MVP.md), [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md) (`SinkLabel`, `path` tool), [ARCHITECTURE.md](./ARCHITECTURE.md) § Stage boundaries, [EVALUATION_CASES.md](./EVALUATION_CASES.md) (suite labels).

---

## Two sources of truth

| Source | Role in v0 | Authority |
|--------|------------|-----------|
| **Suite labels** | Hand-labeled `entry_point` and `expected` sinks in [EVALUATION_CASES.md](./EVALUATION_CASES.md) | **Ground truth for scoring** |
| **Product discovery** | Heuristics that classify symbols as candidate entries/sinks during Extract | **Runtime classification for MCP `path`** |

**Rules:**

1. Suite labels are never overwritten by heuristics during eval scoring.
2. Product heuristics must **converge toward** suite labels on R1–R3 and the control fixture — not replace hand labels in v0.
3. When heuristics miss a suite-labeled entry or sink, report **honest partial** (`paths` empty or incomplete, `unresolved` populated) per [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md).
4. When heuristics fire on symbols the suite did not label, include them only at appropriate discovery confidence — never upgrade to high structural confidence without proof.

---

## Stage placement

Per [ARCHITECTURE.md](./ARCHITECTURE.md):

```text
Parse → Extract → Resolve → Store → Query → MCP
              ↑                    ↑
    candidate entries/sinks    DI wiring (FastAPI Depends)
    produced here              produces resolve edges, not
                               new entry/sink candidates
```

- **Extract** emits **candidate** entries and sinks with discovery metadata (kind, heuristic, discovery confidence).
- **Resolve** builds call edges between symbols; it does **not** invent new entry or sink classifications. FastAPI `Depends` / `Annotated` wiring ([`src/repomagic/stages/python/wiring.py`](../src/repomagic/stages/python/wiring.py)) adds confident handler→dependency edges at this stage.
- **Query / MCP** uses resolved edges plus Extract candidates to answer `path` toward terminal sinks.

---

## Shared location shape

Align with MCP `Location` and eval case `entry_point.location`:

```json
{
  "file": "internal/rest/task_handler.go",
  "start_line": 36,
  "end_line": 82,
  "symbol": "TaskHandler.CreateTask"
}
```

| Field | Required | Notes |
|-------|----------|-------|
| `file` | yes | Repo-relative path |
| `start_line` | yes | 1-based |
| `end_line` | no | Inclusive end when known (handlers often span a block) |
| `symbol` | no | Qualified or local name at location |

---

## Discovery confidence (distinct from edge confidence)

**Discovery confidence** applies to *classification* of a symbol as an entry or sink candidate. It is separate from **edge confidence** (`confident` | `hypothesis`) in the MCP contract, which applies to *call resolution*.

| Tier | Meaning for discovery |
|------|------------------------|
| `confident` | Heuristic matched with structural proof (e.g. symbol is the registered handler for a route; call is to a known sqlx method on a typed receiver) |
| `hypothesis` | Weak pattern match (name suffix, string literal, untyped interface call site) |

Rules:

- Always attach a **heuristic id** (closed set below) and **discovery confidence** to each candidate.
- Never treat discovery `hypothesis` as equivalent to suite ground truth.
- Edge confidence and discovery confidence are independent: a confident edge can terminate at a hypothesis-classified sink.

---

## Harness-only heuristic

| Heuristic id | Stage | Notes |
|--------------|-------|-------|
| `manual_suite_label` | Eval harness | Injected from eval case `entry_point` / `expected` during scoring runs. **Not** emitted by product Extract at MCP runtime. |

---

## Entry model

### Entry kinds (v0)

| Kind | Description | Suite examples |
|------|-------------|----------------|
| `http_handler` | Symbol invoked for an HTTP route | R2 `TaskHandler.CreateTask`, R3 `Handler.Create`, R1 `login_access_token` |
| `function` | Non-HTTP entry (startup, config load, CLI) | Control `Entry()`, R2 `run → NewPostgreSQL` |

Kinds are closed for v0. FastAPI route decorators use `http_handler` with heuristic `fastapi_api_route_decorator` (P4 shipped).

### Candidate entry record (extract output)

```json
{
  "kind": "http_handler",
  "location": { "file": "internal/rest/task_handler.go", "start_line": 36, "end_line": 82, "symbol": "TaskHandler.CreateTask" },
  "heuristic": "openapi_server_interface",
  "discovery_confidence": "confident",
  "route_hint": "POST /tasks"
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `kind` | yes | `http_handler` or `function` |
| `location` | yes | Symbol location |
| `heuristic` | yes | Heuristic id from table below |
| `discovery_confidence` | yes | `confident` or `hypothesis` |
| `route_hint` | no | Method/path when known from registration |

### Go entry heuristics — shipped (product Extract)

Implemented in [`src/repomagic/stages/go/labels.py`](../src/repomagic/stages/go/labels.py) → `apply_entry_sink_labels`.

| Heuristic id | Pattern | Discovery confidence | Notes |
|--------------|---------|----------------------|-------|
| `openapi_server_interface` | Method on generated/server interface implemented by handler struct (R2 pattern) | confident | Match struct method to interface binding in `main` / wiring |
| `chi_route_method` | Handler passed to `r.Get`, `r.Post`, `r.Put`, `r.Delete`, `r.Patch`, `r.Route`, … on `chi.Router` | confident | R3 pressure |
| `http_handle_func` | Argument to `http.Handle`, `http.HandleFunc` | confident | Legacy net/http |
| `mux_route_method` | Handler passed to `mux.Handle`, `mux.HandleFunc`, method-specific route helpers | confident | |
| `function_entry_by_name` | Func named `Entry` or `main` | hypothesis | Control fixture; weak elsewhere |

**Non-goals (v0):** full DI/middleware graph, ent/gin/echo packs, automatic OpenAPI spec parsing.

### Python / FastAPI entry heuristics — shipped (product Extract)

Implemented in [`src/repomagic/stages/python/labels.py`](../src/repomagic/stages/python/labels.py).

| Heuristic id | Pattern | Discovery confidence | Notes |
|--------------|---------|----------------------|-------|
| `fastapi_api_route_decorator` | Function decorated with `APIRouter` / `FastAPI` HTTP method helpers (`.post`, `.get`, …) | confident | R1 `login_access_token`, `create_item` |

### Python / FastAPI entry heuristics — planned-not-v0

| Heuristic id | Pattern | Notes |
|--------------|---------|-------|
| `function_entry_by_name` | Exported func named `main` or suite-labeled symbol | Not implemented in Python Extract today; Go-only for control `Entry` / `main` |

### Python / FastAPI Resolve wiring (not Extract entry/sink)

| Heuristic id | Stage | Pattern | Notes |
|--------------|-------|---------|-------|
| `fastapi_depends_annotated` | Resolve | `Annotated[..., Depends(fn)]` type alias on parameter (`SessionDep`, `CurrentUser`) | Confident handler → dependency function edge when alias + import proof in index ([`wiring.py`](../src/repomagic/stages/python/wiring.py)). IR default on `DependencyBinding`; not an entry/sink candidate. |

### Java / Spring entry heuristics — shipped (product Extract)

Implemented in [`src/repomagic/stages/java/labels.py`](../src/repomagic/stages/java/labels.py).

| Heuristic id | Pattern | Discovery confidence | Notes |
|--------------|---------|----------------------|-------|
| `spring_request_mapping` | `@RestController` / `@Controller` class method with `@GetMapping`, `@PostMapping`, `@PutMapping`, `@DeleteMapping`, `@PatchMapping`, or `@RequestMapping` | confident | R4 `postArticle`, `loginUser` |

### Java / Spring Resolve wiring (not Extract entry/sink)

| Heuristic id | Stage | Pattern | Notes |
|--------------|-------|---------|-------|
| `spring_constructor_field` | Extract → Resolve | Constructor `this.field = param` on `@RestController` / service classes | Emits `FieldBinding` in [`wiring.py`](../src/repomagic/stages/java/wiring.py); Resolve uses binding for interface-typed field method hops. |

---

## Sink model

### Sink kinds (v0)

Per MCP `SinkLabel`: `db` | `config`.

| Kind | Description | Suite examples |
|------|-------------|----------------|
| `db` | Database read/write/open | `InsertTask`, `QueryRowContext`, `pgxpool.New`, control `SinkDB` |
| `config` | Environment or config struct read | `os.Getenv`, `conf.Get`, `settings.ACCESS_TOKEN_EXPIRE_MINUTES` |

**Config sink Extract heuristics shipped** in pitch **P10** (`os_getenv`, `env_config_get`, `settings_field_read`, `pgx_pool_open`). DB sinks remain required for R2/R3/R1 HTTP→DB success.

### Candidate sink record (extract output)

```json
{
  "kind": "db",
  "location": { "file": "internal/postgresql/db/tasks.sql.go", "start_line": 42, "symbol": "Queries.InsertTask" },
  "heuristic": "sql_exec_method",
  "discovery_confidence": "confident",
  "operation_hint": "INSERT"
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `kind` | yes | `db` or `config` |
| `location` | yes | Symbol or call-site location |
| `heuristic` | yes | Heuristic id from table below |
| `discovery_confidence` | yes | `confident` or `hypothesis` |
| `operation_hint` | no | SQL verb, env key, config field when extractable |

### Go sink heuristics — `db` — shipped (product Extract)

| Heuristic id | Pattern | Discovery confidence | Notes |
|--------------|---------|----------------------|-------|
| `generated_query_func` | Method on generated `Queries` struct (sqlc pattern) | confident | R2 `InsertTask` / `DeleteTask` |
| `sql_exec_method` | Call to `.Exec`, `.ExecContext`, `.Get`, `.GetContext`, `.Query`, `.QueryContext`, `.QueryRow`, `.QueryRowContext`, `.Select`, `.SelectContext` on sqlx/database/sql/pgx receivers | confident | R2/R3 primary |
| `db_sink_by_name` | Func named exactly `SinkDB` | hypothesis | Control fixture only |

### Go sink heuristics — `db` — planned-not-v0

| Heuristic id | Pattern | Notes |
|--------------|---------|-------|
| `sql_prepare_named` | sqlx named query helpers | Not implemented in `go/labels.py` |
| `pgx_pool_open` | `pgxpool.New`, `pool.Ping`, `pgx.Connect` | confident | R2 startup config→DB open (P10) |
| `repository_method_name` | Method on type named `*Repository`, `*Store`, `*Queries` with write/read verb in name | Python-only today (see below) |

### Python / FastAPI sink heuristics — `db` — shipped (product Extract)

| Heuristic id | Pattern | Discovery confidence | Notes |
|--------------|---------|----------------------|-------|
| `sqlmodel_session_write` | `session.add`, `session.commit`, `session.refresh`, … | confident (hypothesis when receiver untyped) | R1 create-item inline persistence |
| `sqlmodel_session_exec` | `session.exec`, `session.execute`, … | confident (hypothesis when receiver untyped) | R1 login authenticate lookup |
| `repository_method_name` | Same-named CRUD helper (e.g. unused `crud.create_item`) | hypothesis | Must not become confident call edge from handler |

### Java / Spring sink heuristics — `db` — shipped (product Extract)

Implemented in [`src/repomagic/stages/java/labels.py`](../src/repomagic/stages/java/labels.py).

| Heuristic id | Pattern | Discovery confidence | Notes |
|--------------|---------|----------------------|-------|
| `spring_data_repository_method` | Interface extending `Repository` / `CrudRepository` / `JpaRepository` with `save`, `saveAll`, `delete*`, `find*`, `exists*`, or `count*` methods | confident | R4 `ArticleRepository.save`, `UserRepository.findFirstByEmail` |

### TypeScript / Express entry heuristics — shipped (P19)

Implemented in [`src/repomagic/stages/typescript/labels.py`](../src/repomagic/stages/typescript/labels.py).

| Heuristic id | Pattern | Discovery confidence | Notes |
|--------------|---------|----------------------|-------|
| `express_router_method` | `router`/`app` `.get`/`.post`/`.put`/`.delete`/`.patch` route registration with handler callback | confident | R5 `postArticleHandler` on `/articles` |

### TypeScript / Express sink heuristics — `db` — shipped (P19)

| Heuristic id | Pattern | Discovery confidence | Notes |
|--------------|---------|----------------------|-------|
| `prisma_client_method` | `prisma.<model>.create` / `find*` / `update` / `delete` / … | confident | R5 `prisma.article.create` |
| `mongoose_model_method` | `<instance>.save`, `.remove`, `.find`, … on model instances | confident | R6 `article.save()` |

### Go sink heuristics — `config` — shipped (P10)

| Heuristic id | Pattern | Discovery confidence | Notes |
|--------------|---------|----------------------|-------|
| `os_getenv` | `os.Getenv`, `os.LookupEnv` | confident | R2 envvar fallback reads |
| `env_config_get` | `.Get(` on config/env wrapper types (R2 `Configuration.Get`) | confident | R2 config→DB open |
| `struct_field_config_read` | Field access on typed config struct loaded at startup | hypothesis | Not required for P10 proofs |

### Python / FastAPI sink heuristics — `config` — shipped (P10)

| Heuristic id | Pattern | Discovery confidence | Notes |
|--------------|---------|----------------------|-------|
| `settings_field_read` | `settings.<FIELD>` attribute read on module settings instance | confident | R1 `r1-config-settings` consumer |

---

## Suite label integration

Eval cases use YAML fields:

```yaml
entry_point:
  kind: http_handler
  location: internal/rest/task_handler.go:36-82 (TaskHandler.CreateTask)
  identity: CreateTask HTTP handler
expected:
  - db.Queries.InsertTask (internal/postgresql/db/tasks.sql.go) DB sink
```

**Harness behavior (later scopes):**

1. Load suite labels for the repo/case id.
2. Run product Extract heuristics independently.
3. Score overlap: product candidates vs `entry_point` + `expected` paths.
4. `must_not` checks fail on high-confidence **false edges**, not merely on missed discovery candidates.

**Product MCP behavior:**

- `path` entry argument may be a suite-labeled location or any discovered entry candidate.
- Terminal `sink` in response uses MCP `SinkLabel` shape; kind must be `db` or `config`.

Labeled-vs-product-proven distinction for suite cases: [EVALUATION_CASES.md](./EVALUATION_CASES.md) § Labeled vs product-proven.

---

## Worked anchors

### Control — same-file chain (`ctrl-same-file-chain`)

Fixture: [eval/fixtures/same-file-chain/chain.go](../eval/fixtures/same-file-chain/chain.go)

| Symbol | Classification | Heuristic (product Extract) |
|--------|----------------|----------------------------|
| `Entry` | entry, kind `function` | `function_entry_by_name` |
| `SinkDB` | sink, kind `db` | `db_sink_by_name` |

Expected path: Entry → Mid → SinkDB (same file). If discovery misses `Entry` or `SinkDB`, do not trust other suite scores.

### R2 — HTTP create task → DB (`r2-http-create-task-db`)

| Symbol | Classification | Heuristic (product Extract) |
|--------|----------------|----------------------------|
| `TaskHandler.CreateTask` | entry, kind `http_handler` | `openapi_server_interface` |
| `db.Queries.InsertTask` | sink, kind `db` | `generated_query_func` |

`must_not`: high-confidence edge from CreateTask directly to elasticsearch/redis/kafka without postgresql InsertTask.

### R3 — Chi handler → sqlx store (`r3-http-resource-store`)

| Symbol | Classification | Heuristic (product Extract) |
|--------|----------------|----------------------------|
| `Handler.Create` | entry, kind `http_handler` | `chi_route_method` |
| sqlx `QueryRowContext` with INSERT | sink, kind `db` | `sql_exec_method` |

`must_not`: high-confidence path that only hits ent-generated `BookCreate` when handler uses sqlx repository.

### R3 — Chi handler → sqlx store read (`r3-http-book-get-store`)

| Symbol | Classification | Heuristic (product Extract) |
|--------|----------------|----------------------------|
| `Handler.Get` | entry, kind `http_handler` | `chi_route_method` |
| sqlx `GetContext` with SELECT | sink, kind `db` | `sql_exec_method` |

`must_not`: high-confidence path that uses `InsertBook` / Create for this read handler.

### R1 — FastAPI login → DB (`r1-http-login-db`)

| Symbol | Classification | Heuristic (product Extract) |
|--------|----------------|----------------------------|
| `login_access_token` | entry, kind `http_handler` | `fastapi_api_route_decorator` |
| `crud.authenticate` / `session.exec` | sink, kind `db` | `sqlmodel_session_exec` |

`must_not`: high-confidence path through unused item CRUD; name-only edge to wrong `create_item`.

### R1 — FastAPI create item → DB (`r1-http-create-item-db`)

| Symbol | Classification | Heuristic (product Extract) |
|--------|----------------|----------------------------|
| `create_item` | entry, kind `http_handler` | `fastapi_api_route_decorator` |
| inline `session.add` / `commit` | sink, kind `db` | `sqlmodel_session_write` |

`must_not`: high-confidence edge from handler to unused `crud.create_item` (same-name trap; `repository_method_name` is hypothesis-only).

---

## Rabbit holes and guardrails

From P3 pitch and [FAILURE_ANALYSIS.md](./FAILURE_ANALYSIS.md):

1. **Framework blindness** — v0 product Extract covers net/http, Chi, mux, sqlx/sqlc-style queries, and FastAPI/SQLModel. Unknown frameworks → hypothesis or unresolved, not confident false edges.
2. **False high-confidence sinks** — Do not mark logging, metrics, or message-broker publish as `db` sinks unless suite labels them.
3. **Name collisions** — Same-named functions across packages (e.g. unused `crud.create_item` on R1) must not produce confident edges; discovery heuristics alone do not resolve calls.
4. **Secondary paths** — R2 `msgBroker.Created` after persist is optional for hit; primary DB sink is `InsertTask`.
5. **Doc vs product drift** — Treat [`go/labels.py`](../src/repomagic/stages/go/labels.py) and [`python/labels.py`](../src/repomagic/stages/python/labels.py) as source of truth for shipped heuristic ids; planned-not-v0 and cut tables are aspirational.

---

## Non-goals (this document)

| Deferred to | Topic |
|-------------|-------|
| P3 scope 22 (Stage IR sketch) | Formal IR types for extract candidates → [STAGE_IR.md](./STAGE_IR.md) |
| ~~P3 scope 23 (stub interfaces)~~ | Python stubs at [`src/repomagic/stages/`](../src/repomagic/stages/) |
| ~~P3 scopes 18–21 (build)~~ | Same-file green, import-aware resolve, label wiring, MCP server → shipped |
| ~~P4~~ | ~~FastAPI framework entry/sink heuristics (R1)~~ → [`src/repomagic/stages/python/`](../src/repomagic/stages/python/) |
| ~~**P10**~~ | ~~Config-sink Extract heuristics~~ → shipped [`P10_PATH_FIDELITY.md`](./P10_PATH_FIDELITY.md) |
| Planned-not-v0 | Go `sql_prepare_named`; Python `function_entry_by_name` |
| ~~H2~~ | ~~Postgres inventory, Zoekt MCP~~ → [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md), [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md), [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md); barium cut |

---

## Done-when (this document)

Implementers of Extract and later build scopes can:

1. Classify a Go or Python symbol as an entry or sink candidate using the **shipped** closed kinds and heuristic ids above.
2. Attach discovery confidence without inventing new kinds or conflating it with edge confidence.
3. Explain how suite labels, harness-only ids, and product heuristics interact during eval vs MCP runtime.
4. Map control, R2, R3, and R1 anchor symbols to **shipped** heuristics without ad-hoc rules.
5. Distinguish planned-not-v0 and cut ids from what product Extract emits today.
6. Classify config sinks using **shipped** P10 heuristic ids (`os_getenv`, `env_config_get`, `settings_field_read`, `pgx_pool_open`).

---

## Changelog

### 0.3.0

- P10 shipped: Go config heuristics + `pgx_pool_open`; Python `settings_field_read`; multi-kind sink indexing for MCP `path`.

- P8 scope 84: align heuristic tables with shipped `go/labels.py` and `python/labels.py`; split shipped / planned-not-v0 / cut (P10 config) / harness-only; fix `db_sink_by_name` and Go `function_entry_by_name` to match implementation; clarify `fastapi_depends_annotated` as Resolve wiring.

### 0.1.0

- Initial shaping doc (P3 scope 17): entry/sink kinds, Go v0 heuristics, suite vs product rules, worked anchors.
