# MCP Tool Contract — v0 Structure Tools

## Purpose

Define the **agent-facing MCP tool I/O contract** for v0 structure tools: `path`, `callers`, and `callees`. Contract shaped in P3 scope 16; MCP server shipped in scope 21 ([`src/repomagic/mcp/server.py`](../src/repomagic/mcp/server.py), `uv run repomagic-mcp`); live query path Neo4j-backed in P5 scope 45 ([`src/repomagic/query/store.py`](../src/repomagic/query/store.py)); in-memory `GraphIndex` retained for eval/unit tests.

Related docs: [MVP.md](./MVP.md), [ARCHITECTURE.md](./ARCHITECTURE.md) § Evidence vs hypothesis, [EVALUATION_SUITE.md](./EVALUATION_SUITE.md) § Agent-behavior evaluation protocol, [EVALUATION_CASES.md](./EVALUATION_CASES.md).

---

## Tool family (v0)

| Tool | Purpose |
|------|---------|
| `path` | Trace from an entry toward labeled sinks; return ordered hops with confidence |
| `callers` | Structural callers of a symbol, filterable by min confidence |
| `callees` | Structural callees of a symbol, filterable by min confidence |

**Out of scope for this contract:** Zoekt/search MCP → [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md); Postgres inventory MCP → [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) (H2 scope 34); barium attachment tools (deferred per [MVP.md](./MVP.md)).

---

## Shared types

All structure tools return **edges and locations**, not narrative-only answers. Every structural claim carries confidence tier and resolution method.

### `Location`

```json
{
  "file": "internal/rest/task_handler.go",
  "start_line": 36,
  "end_line": 82,
  "symbol": "TaskHandler.CreateTask"
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `file` | yes | Repo-relative path |
| `start_line` | yes | 1-based start line |
| `end_line` | no | 1-based end line (inclusive) |
| `symbol` | no | Human-readable symbol name at this location |

### `SymbolRef`

A symbol handle for tool arguments. Either a `Location` or a stable graph id (implementation detail; callers may pass location until ids exist).

```json
{
  "location": { "file": "eval/fixtures/same-file-chain/chain.go", "start_line": 11, "symbol": "Mid" },
  "qualified_name": "samefilechain.Mid",
  "package": "samefilechain"
}
```

### `Confidence`

Enum: `confident` | `hypothesis`

- No numeric confidence score in v0.
- `confident`: same-file AST resolution; import-qualified cross-package resolution; barium-confirmed (reserved for later).
- `hypothesis`: name-only match across files; weak heuristics; LLM-suggested hop without structural support.

Agents must be able to request confident-only answers or include hypotheses explicitly. Hypotheses are never upgraded to confident in the response.

### `ResolutionMethod`

Closed string set for v0:

| Method | Meaning |
|--------|---------|
| `same_file_ast` | Call resolved within one file via AST |
| `import_resolved` | Callee resolved via import/package binding |
| `name_heuristic` | Same-name match without import proof |
| `unresolved` | Call site known; target not resolved |

**Reserved for later (document only):** `barium_confirmed`, `validator_x`.

### `Edge`

```json
{
  "from": { "file": "chain.go", "start_line": 6, "symbol": "Entry" },
  "to": { "file": "chain.go", "start_line": 11, "symbol": "Mid" },
  "confidence": "confident",
  "method": "same_file_ast",
  "call_site": { "file": "chain.go", "start_line": 7, "end_line": 7 }
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `from` | yes | Caller symbol location |
| `to` | yes | Callee symbol location |
| `confidence` | yes | `confident` or `hypothesis` |
| `method` | yes | Resolution method (see table) |
| `call_site` | no | Source line of the call expression |

### `SinkLabel`

When a path terminates at a labeled sink:

```json
{
  "kind": "db",
  "location": { "file": "internal/postgresql/db/tasks.sql.go", "start_line": 42, "symbol": "Queries.InsertTask" }
}
```

Sink kinds for v0: `db`, `config`. Entry/sink discovery heuristics: [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md). This contract only defines how sinks appear in `path` results.

---

## Tool: `path`

Trace from an entry point toward sinks. Returns one or more paths as ordered edge lists.

### Arguments

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `repo` | string | required | Suite repo id (e.g. `MarioCarrion/todo-api-microservice-example@67d074…`) or local path key |
| `entry` | `SymbolRef` | required | Starting symbol (HTTP handler, function, etc.) |
| `toward` | string[] | omit = any | Filter terminal sinks: `["db"]`, `["config"]`, `["db","config"]` |
| `include_hypotheses` | boolean | `false` | When false, only `confident` edges in `paths`; hypotheses omitted (not upgraded). When true, paths may include `hypothesis` edges, each labeled |
| `max_hops` | integer | `32` | Maximum hops per path |
| `max_paths` | integer | `10` | Maximum distinct paths returned |

### Result

```json
{
  "paths": [
    {
      "hops": [ /* Edge[] ordered from entry toward sink */ ],
      "sink": { "kind": "db", "location": { /* Location */ } }
    }
  ],
  "unresolved": [
    {
      "call_site": { "file": "...", "start_line": 0 },
      "reason": "interface_call",
      "method": "unresolved"
    }
  ]
}
```

| Field | Description |
|-------|-------------|
| `paths` | Zero or more paths; each path is an ordered list of edges plus optional terminal `sink` |
| `unresolved` | Call sites on considered paths that could not be resolved — first-class, not silent |

**Filtering rules:**

- `include_hypotheses=false`: every edge in `paths[].hops` has `confidence: "confident"`.
- `include_hypotheses=true`: edges may be `hypothesis`; each edge must retain its tier and method.
- Empty `paths` with populated `unresolved` is valid (honest partial).
- High-confidence false edges violate this contract and fail eval `must_not` checks — see examples below.

---

## Tool: `callers`

List symbols that call the given symbol.

### Arguments

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `repo` | string | required | Repo id or path key |
| `symbol` | `SymbolRef` | required | Target symbol |
| `min_confidence` | `Confidence` | `confident` | Minimum tier: `confident` includes only confident edges; `hypothesis` includes both tiers |
| `limit` | integer | `50` | Max edges returned |

### Result

```json
{
  "edges": [ /* Edge[]; direction caller → symbol */ ],
  "unresolved": [ /* optional stubs for known call sites without target */ ]
}
```

---

## Tool: `callees`

List symbols called by the given symbol.

### Arguments

Same as `callers`.

### Result

Same shape as `callers`; edges run `symbol → callee`.

---

## Non-goals (this document)

- Entry/sink **discovery** heuristics → [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md)
- Stage IR / graph persistence schema → [STAGE_IR.md](./STAGE_IR.md) (extract IR); graph store → [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md)
- ~~MCP server implementation~~ → [`src/repomagic/mcp/server.py`](../src/repomagic/mcp/server.py) (P3 scope 21; `uv run repomagic-mcp`)
- ~~Neo4j-backed live query path~~ → [`src/repomagic/query/store.py`](../src/repomagic/query/store.py) + [`src/repomagic/graph/queries.py`](../src/repomagic/graph/queries.py) (P5 scope 45; tests in [`tests/test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py))
- Inventory, Zoekt, barium tool families → [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) (inventory, H2 scope 34; handlers shipped P5 scope 42); [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md) (search, H2 scope 35; handlers shipped P5 scope 43); barium deferred

---

## Worked examples

### Example 1 — Control: same-file chain (`ctrl-same-file-chain`)

Fixture: [eval/fixtures/same-file-chain/chain.go](../eval/fixtures/same-file-chain/chain.go)

#### `path` request

```json
{
  "repo": "eval/fixtures/same-file-chain",
  "entry": {
    "location": { "file": "chain.go", "start_line": 6, "symbol": "Entry" }
  },
  "toward": ["db"],
  "include_hypotheses": false,
  "max_hops": 8,
  "max_paths": 5
}
```

#### `path` response (illustrative)

```json
{
  "paths": [
    {
      "hops": [
        {
          "from": { "file": "chain.go", "start_line": 6, "symbol": "Entry" },
          "to": { "file": "chain.go", "start_line": 11, "symbol": "Mid" },
          "confidence": "confident",
          "method": "same_file_ast",
          "call_site": { "file": "chain.go", "start_line": 7 }
        },
        {
          "from": { "file": "chain.go", "start_line": 11, "symbol": "Mid" },
          "to": { "file": "chain.go", "start_line": 16, "symbol": "SinkDB" },
          "confidence": "confident",
          "method": "same_file_ast",
          "call_site": { "file": "chain.go", "start_line": 12 }
        }
      ],
      "sink": {
        "kind": "db",
        "location": { "file": "chain.go", "start_line": 16, "symbol": "SinkDB" }
      }
    }
  ],
  "unresolved": []
}
```

#### `callers` request (`Mid`)

```json
{
  "repo": "eval/fixtures/same-file-chain",
  "symbol": {
    "location": { "file": "chain.go", "start_line": 11, "symbol": "Mid" }
  },
  "min_confidence": "confident",
  "limit": 10
}
```

#### `callers` response

```json
{
  "edges": [
    {
      "from": { "file": "chain.go", "start_line": 6, "symbol": "Entry" },
      "to": { "file": "chain.go", "start_line": 11, "symbol": "Mid" },
      "confidence": "confident",
      "method": "same_file_ast",
      "call_site": { "file": "chain.go", "start_line": 7 }
    }
  ],
  "unresolved": []
}
```

#### `callees` request (`Mid`)

```json
{
  "repo": "eval/fixtures/same-file-chain",
  "symbol": {
    "location": { "file": "chain.go", "start_line": 11, "symbol": "Mid" }
  },
  "min_confidence": "confident",
  "limit": 10
}
```

#### `callees` response

```json
{
  "edges": [
    {
      "from": { "file": "chain.go", "start_line": 11, "symbol": "Mid" },
      "to": { "file": "chain.go", "start_line": 16, "symbol": "SinkDB" },
      "confidence": "confident",
      "method": "same_file_ast",
      "call_site": { "file": "chain.go", "start_line": 12 }
    }
  ],
  "unresolved": []
}
```

---

### Example 2 — R2: HTTP create task → DB (`r2-http-create-task-db`)

Case: [EVALUATION_CASES.md](./EVALUATION_CASES.md) — `MarioCarrion/todo-api-microservice-example@67d0742177b5dbc9ddfcddaf4769d814d8ba0d5d`

#### `path` request

```json
{
  "repo": "MarioCarrion/todo-api-microservice-example@67d0742177b5dbc9ddfcddaf4769d814d8ba0d5d",
  "entry": {
    "location": {
      "file": "internal/rest/task_handler.go",
      "start_line": 36,
      "end_line": 82,
      "symbol": "TaskHandler.CreateTask"
    }
  },
  "toward": ["db"],
  "include_hypotheses": false,
  "max_hops": 16,
  "max_paths": 5
}
```

#### `path` response (illustrative — strict import-aware at scope 19)

With `include_hypotheses=false`, only import-proof hops are confident. On the pinned repo, `postgresql.Task.Create` → `db.Queries.InsertTask` is confident; handler/service interface hops resolve when `cmd/rest-server` wiring is indexed (P3 scope 24) or remain `unresolved` without wiring; with `include_hypotheses=true`, same-name weak hops (e.g. handler → elasticsearch `Task.Create`) appear as `name_heuristic` / `hypothesis` (P3 scope 25).

```json
{
  "paths": [
    {
      "hops": [
        {
          "from": {
            "file": "internal/postgresql/task.go",
            "start_line": 18,
            "symbol": "Task.Create"
          },
          "to": {
            "file": "internal/postgresql/db/tasks.sql.go",
            "start_line": 42,
            "symbol": "Queries.InsertTask"
          },
          "confidence": "confident",
          "method": "import_resolved",
          "call_site": { "file": "internal/postgresql/task.go", "start_line": 47 }
        }
      ],
      "sink": {
        "kind": "db",
        "location": {
          "file": "internal/postgresql/db/tasks.sql.go",
          "start_line": 42,
          "symbol": "Queries.InsertTask"
        }
      }
    }
  ],
  "unresolved": [
    {
      "call_site": { "file": "internal/rest/task_handler.go", "start_line": 47 },
      "reason": "framework_opaque",
      "method": "unresolved",
      "note": "Interface-typed field svc (TaskService); concrete type wired in cmd/rest-server"
    }
  ]
}
```

Line numbers in this example are approximate for illustration; implementations must match the pinned repo revision.

#### Hypothesis mode (when `include_hypotheses=true`)

A weak same-name link **must** appear as hypothesis, never as confident:

```json
{
  "from": { "file": "internal/rest/task_handler.go", "start_line": 36, "symbol": "TaskHandler.CreateTask" },
  "to": { "file": "internal/elasticsearch/task.go", "start_line": 10, "symbol": "Task.Create" },
  "confidence": "hypothesis",
  "method": "name_heuristic",
  "call_site": { "file": "internal/rest/task_handler.go", "start_line": 58 }
}
```

#### Contract violations (`must_not` from eval case)

The following responses **break** this contract and score **misleading** on the suite:

1. **High-confidence skip to wrong backend:** `CreateTask` → `elasticsearch.Task.Create` or `kafka.Task.Create` as the primary persist path with `confidence: "confident"` when the labeled sink is `postgresql.InsertTask`.
2. **High-confidence wrong handler path:** confident edges linking `CreateTask` to `DeleteTask` or `UpdateTask` callees as the create path.
3. **Silent gaps:** returning a narrative path without `unresolved` when `TaskService` interface calls cannot be resolved.
4. **Hypothesis smuggled as confident:** any `name_heuristic` edge returned with `confidence: "confident"`.

Honest partial is valid: confident hops through handler → service → repo with `unresolved` for interface wiring, or `partial` path recovery in scoring terms.

---

## Agent evaluation alignment

Scored agent runs ([EVALUATION_SUITE.md](./EVALUATION_SUITE.md)) use fixed prompts and v0 tools only:

1. Answer the case `question` using `path` (and `callers`/`callees` when available).
2. Prefer high-confidence structural answers; label uncertainty as hypothesis.
3. Record raw MCP JSON responses for scoring against `expected` and `must_not`.

Implementers should treat **Pydantic models in [`src/repomagic/mcp/contract.py`](../src/repomagic/mcp/contract.py) as the field-level source of truth**; this document owns semantics, workflows, and examples. MCP `tools/list` JSON Schema is derived from those models (see [CONTRACT_SOT.md](./CONTRACT_SOT.md)); optional exports live under [`schema/mcp/`](../schema/mcp/).

MCP `unresolved.reason` is free-form diagnostic text (examples like `interface_call` and `interface_field_call` are illustrative, not a closed enum).

---

## Changelog

### 0.1.4

- P5 scope 45: Live query path Neo4j-backed — [`src/repomagic/query/store.py`](../src/repomagic/query/store.py) + [`src/repomagic/graph/queries.py`](../src/repomagic/graph/queries.py); in-memory `GraphIndex` retained for eval/unit tests

### 0.1.3

- P3 scope 25: Go resolve emits `name_heuristic` / `hypothesis` edges for name-only matches; MCP `include_hypotheses` surfaces them without upgrading to confident

### 0.1.2

- P3 scope 21: Implemented query layer at [`src/repomagic/query/`](../src/repomagic/query/) and stdio MCP server at [`src/repomagic/mcp/server.py`](../src/repomagic/mcp/server.py) (`path`, `callers`, `callees` with confident vs hypothesis filtering)

### 0.1.1

- Added typed Pydantic I/O models in `repomagic.mcp.contract` (`PathRequest`/`PathResult`, `CallersRequest`/`CalleesRequest`, `EdgesResult`, `SymbolRef`, `SinkLabel`, `UnresolvedItem`)
- Clarified MCP `unresolved.reason` as free-form diagnostic text

### 0.1.0

- Initial v0 contract shaped in P3 scope 16 (`MCP tool contract sketch`)
- Tools: `path`, `callers`, `callees`
- Shared types, filtering semantics, control + R2 worked examples
