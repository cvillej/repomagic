# Entry and Sink Discovery — v0 Model

## Purpose

Define how **entry points** and **sinks** are discovered, classified, and labeled in v0 of the thin Go path tracer. Discovery model shaped in P3 scope 17; Go label wiring shipped in scope 20 ([`src/repomagic/stages/go/labels.py`](../src/repomagic/stages/go/labels.py)).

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
              ↑
    candidate entries/sinks produced here
```

- **Extract** emits **candidate** entries and sinks with discovery metadata (kind, heuristic, discovery confidence).
- **Resolve** builds call edges between symbols; it does **not** invent new entry or sink classifications.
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

## Entry model

### Entry kinds (v0)

| Kind | Description | Suite examples |
|------|-------------|----------------|
| `http_handler` | Symbol invoked for an HTTP route | R2 `TaskHandler.CreateTask`, R3 `Handler.Create`, R1 `login_access_token` |
| `function` | Non-HTTP entry (startup, config load, CLI) | Control `Entry()`, R2 `run → NewPostgreSQL` |

Kinds are closed for v0. ~~FastAPI framework-specific entry kinds defer to P4.~~ FastAPI route decorators use `http_handler` with heuristic `fastapi_api_route_decorator` (P4).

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

### Go v0 entry heuristics

| Heuristic id | Pattern | Discovery confidence | Notes |
|--------------|---------|----------------------|-------|
| `http_handle_func` | Argument to `http.Handle`, `http.HandleFunc` | confident | Legacy net/http |
| `chi_route_method` | Handler passed to `r.Get`, `r.Post`, `r.Put`, `r.Delete`, `r.Patch`, `r.Route`, … on `chi.Router` | confident | R3 pressure |
| `mux_route_method` | Handler passed to `mux.Handle`, `mux.HandleFunc`, method-specific route helpers | confident | |
| `openapi_server_interface` | Method on generated/server interface implemented by handler struct (R2 pattern) | confident | Match struct method to interface binding in `main` / wiring |
| `function_entry_by_name` | Exported func named `Entry`, `main`, or suite-labeled symbol | hypothesis | Control fixture; weak elsewhere |
| `manual_suite_label` | Injected from eval case `entry_point` during harness runs | confident | Not product runtime; scoring only |

**Non-goals (v0):** full DI/middleware graph, ent/gin/echo packs, automatic OpenAPI spec parsing.

### Python / FastAPI v0 entry heuristics (P4)

| Heuristic id | Pattern | Discovery confidence | Notes |
|--------------|---------|----------------------|-------|
| `fastapi_api_route_decorator` | Function decorated with `APIRouter` / `FastAPI` HTTP method helpers (`.post`, `.get`, …) | confident | R1 `login_access_token`, `create_item` |
| `function_entry_by_name` | Exported func named `main`, suite-labeled symbol | hypothesis | Weak outside control |
| `manual_suite_label` | Injected from eval case `entry_point` during harness runs | confident | Scoring only |

### Python / FastAPI v0 sink heuristics — `db`

| Heuristic id | Pattern | Discovery confidence | Notes |
|--------------|---------|----------------------|-------|
| `sqlmodel_session_write` | `session.add`, `session.commit`, `session.refresh`, … | confident | R1 create-item inline persistence |
| `sqlmodel_session_exec` | `session.exec`, `session.execute`, … | confident | R1 login authenticate lookup |
| `repository_method_name` | Same-named CRUD helper (e.g. unused `crud.create_item`) | hypothesis | Must not become confident call edge from handler |

### Python / FastAPI v0 DI wiring (thin, P4 scope 5)

| Heuristic id | Pattern | Resolution | Notes |
|--------------|---------|------------|-------|
| `fastapi_depends_annotated` | `Annotated[..., Depends(fn)]` type alias on parameter (`SessionDep`, `CurrentUser`) | confident edge handler → `fn` when alias + import proof in index | No general DI container |

---

## Sink model

### Sink kinds (v0)

Per MCP `SinkLabel`: `db` | `config`.

| Kind | Description | Suite examples |
|------|-------------|----------------|
| `db` | Database read/write/open | `InsertTask`, `QueryRowContext`, `pgxpool.New`, control `SinkDB` |
| `config` | Environment or config struct read | `os.Getenv`, `conf.Get`, `settings.ACCESS_TOKEN_EXPIRE_MINUTES` |

Config sinks may be **cut** if P3 appetite tightens (see P3 pitch no-gos / cut list). DB sinks are required for R2/R3 success.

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

### Go v0 sink heuristics — `db`

| Heuristic id | Pattern | Discovery confidence | Notes |
|--------------|---------|----------------------|-------|
| `sql_exec_method` | Call to `.Exec`, `.ExecContext`, `.Query`, `.QueryContext`, `.QueryRow`, `.QueryRowContext` on sqlx/database/sql/pgx receivers | confident | R2/R3 primary |
| `sql_prepare_named` | sqlx named query helpers | confident | |
| `pgx_pool_open` | `pgxpool.New`, `pool.Ping`, `pgx.Connect` | confident | R2 startup case |
| `generated_query_func` | Method on generated `Queries` struct (sqlc pattern) | confident | R2 `InsertTask` / `DeleteTask` |
| `repository_method_name` | Method on type named `*Repository`, `*Store`, `*Queries` with write/read verb in name | hypothesis | Secondary signal only |
| `db_sink_by_name` | Func named `SinkDB` or suffix `DB` / `Store` with empty body (control) | hypothesis | Control fixture |
| `manual_suite_label` | Injected from eval `expected` during harness runs | confident | Scoring only |

### Go v0 sink heuristics — `config`

| Heuristic id | Pattern | Discovery confidence | Notes |
|--------------|---------|----------------------|-------|
| `os_getenv` | `os.Getenv`, `os.LookupEnv` | confident | |
| `env_config_get` | `.Get(` on config/env wrapper types (R2 `Configuration.Get`) | confident | |
| `struct_field_config_read` | Field access on typed config struct loaded at startup | hypothesis | Needs type binding |
| `manual_suite_label` | Injected from eval `expected` during harness runs | confident | Scoring only |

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

---

## Worked anchors

### Control — same-file chain (`ctrl-same-file-chain`)

Fixture: [eval/fixtures/same-file-chain/chain.go](../eval/fixtures/same-file-chain/chain.go)

| Symbol | Classification | Heuristic |
|--------|----------------|-----------|
| `Entry` | entry, kind `function` | `function_entry_by_name` or suite label |
| `SinkDB` | sink, kind `db` | `db_sink_by_name` or suite label |

Expected path: Entry → Mid → SinkDB (same file). If discovery misses `Entry` or `SinkDB`, do not trust other suite scores.

### R2 — HTTP create task → DB (`r2-http-create-task-db`)

| Symbol | Classification | Heuristic |
|--------|----------------|-----------|
| `TaskHandler.CreateTask` | entry, kind `http_handler` | `openapi_server_interface` |
| `db.Queries.InsertTask` | sink, kind `db` | `generated_query_func` / `sql_exec_method` |

`must_not`: high-confidence edge from CreateTask directly to elasticsearch/redis/kafka without postgresql InsertTask.

### R3 — Chi handler → sqlx store (`r3-http-resource-store`)

| Symbol | Classification | Heuristic |
|--------|----------------|-----------|
| `Handler.Create` | entry, kind `http_handler` | `chi_route_method` |
| sqlx `QueryRowContext` with INSERT | sink, kind `db` | `sql_exec_method` |

`must_not`: high-confidence path that only hits ent-generated `BookCreate` when handler uses sqlx repository.

### R1 — FastAPI login → DB (`r1-http-login-db`)

| Symbol | Classification | Heuristic |
|--------|----------------|-----------|
| `login_access_token` | entry, kind `http_handler` | `fastapi_api_route_decorator` |
| `crud.authenticate` / `session.exec` | sink, kind `db` | `sqlmodel_session_exec` |

`must_not`: high-confidence path through unused item CRUD; name-only edge to wrong `create_item`.

### R1 — FastAPI create item → DB (`r1-http-create-item-db`)

| Symbol | Classification | Heuristic |
|--------|----------------|-----------|
| `create_item` | entry, kind `http_handler` | `fastapi_api_route_decorator` |
| inline `session.add` / `commit` | sink, kind `db` | `sqlmodel_session_write` |

`must_not`: high-confidence edge from handler to unused `crud.create_item` (same-name trap).

---

## Rabbit holes and guardrails

From P3 pitch and [FAILURE_ANALYSIS.md](./FAILURE_ANALYSIS.md):

1. **Framework blindness** — v0 covers net/http, Chi, mux, sqlx, pgx, sqlc-style queries only. Unknown frameworks → hypothesis or unresolved, not confident false edges.
2. **False high-confidence sinks** — Do not mark logging, metrics, or message-broker publish as `db` sinks unless suite labels them.
3. **Name collisions** — Same-named functions across packages (e.g. unused `crud.create_item` on R1) must not produce confident edges; discovery heuristics alone do not resolve calls.
4. **Secondary paths** — R2 `msgBroker.Created` after persist is optional for hit; primary DB sink is `InsertTask`.

---

## Non-goals (this document)

| Deferred to | Topic |
|-------------|-------|
| P3 scope 22 (Stage IR sketch) | Formal IR types for extract candidates → [STAGE_IR.md](./STAGE_IR.md) |
| ~~P3 scope 23 (stub interfaces)~~ | Python stubs at [`src/repomagic/stages/`](../src/repomagic/stages/) |
| ~~P3 scopes 18–21 (build)~~ | Same-file green, import-aware resolve, label wiring, MCP server → shipped |
| ~~P4~~ | ~~FastAPI framework entry/sink heuristics (R1)~~ → [`src/repomagic/stages/python/`](../src/repomagic/stages/python/) |
| ~~H2~~ | ~~Postgres inventory, Zoekt MCP~~ → [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md), [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md), [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md); barium cut |

---

## Done-when (this document)

Implementers of Extract and later build scopes can:

1. Classify a Go symbol as an entry or sink candidate using the closed kinds and heuristic ids above.
2. Attach discovery confidence without inventing new kinds or conflating it with edge confidence.
3. Explain how suite labels and product heuristics interact during eval vs MCP runtime.
4. Map control, R2, and R3 anchor symbols to the model without ad-hoc rules.

---

## Changelog

### 0.1.0

- Initial shaping doc (P3 scope 17): entry/sink kinds, Go v0 heuristics, suite vs product rules, worked anchors.
