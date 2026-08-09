# MCP Tool Contract — v0 Inventory Tools

## Purpose

Define the **agent-facing MCP tool I/O contract** for v0 Postgres inventory (facts) tools: `repo_info`, `list_files`, `find_symbol`, `list_imports`, and `list_index_runs`. Contract shaped in H2 scope 34; inventory models and writers shipped in P5 scopes 37, 40; MCP server handlers shipped in P5 scope 42; P13 extensions shipped in scopes 838–839 ([`src/repomagic/inventory/queries.py`](../src/repomagic/inventory/queries.py), MCP in [`src/repomagic/mcp/server.py`](../src/repomagic/mcp/server.py)).

Related docs: [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md) (Postgres 3NF schema), [P13_INVENTORY_GRAPH_EXTENSIONS.md](./P13_INVENTORY_GRAPH_EXTENSIONS.md) (P13 appetite/cuts), [ARCHITECTURE.md](./ARCHITECTURE.md) § Postgres (3NF) — facts and inventory, D6; sibling structure tools: [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md); sibling Zoekt contract: [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md).

---

## Tool family (v0)

| Tool | Purpose |
|------|---------|
| `repo_info` | Repo on disk, last indexed, remote URL, file count, languages; optional generated summary |
| `list_files` | List files under a repo-relative path prefix |
| `find_symbol` | Find symbol locations by name and optional kind filter |
| `list_imports` | List import declarations from the last successful index run, optionally filtered by file path prefix |
| `list_index_runs` | List index-run history for a repo (audit, failed runs, re-index timeline) |

**Out of scope for this contract:** structure tools (`path`, `callers`, `callees`) → [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md); Zoekt/search MCP → [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md); barium attachment tools; eval suite metadata tables not yet in inventory schema.

---

## Shared types

Inventory tools return **deterministic facts** from Postgres `inventory` schema rows. No confidence tiers, resolution methods, or call edges — those belong to structure tools and the graph store.

### Path and line rules

Shared with [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md) and [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md):

| Rule | Detail |
|------|--------|
| File paths | Repo-relative, forward slashes, no leading `./` |
| Line numbers | 1-based, inclusive `end_line` when present |
| Symbol names | Human-readable (`TaskHandler.CreateTask`, `samefilechain.Mid`) |

### `Location`

Same shape as structure tools — a source span in a repo:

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

### `RepoRef`

Every inventory tool accepts a repo handle as a plain string argument `repo`. Callers may pass:

- Absolute `local_path` (canonical inventory key), e.g. `/Users/dev/eval/fixtures/r2-slice`
- Suite repo id (eval harness), e.g. `MarioCarrion/todo-api-microservice-example@67d074…`
- Eval fixture path key, e.g. `eval/fixtures/same-file-chain`

Implementations resolve `repo` to `inventory.repo.local_path` or surrogate `repo_id`. Resolution rules are implementation detail; the contract requires consistent lookup for the same repo across all inventory tools.

### `SymbolKind`

Closed enum matching [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md) `inventory.symbol.kind`:

`func` | `method` | `type` | `var` | `const` | `other`

### `IndexStatus`

Enum from `inventory.index_run.status`:

`running` | `succeeded` | `failed`

### `LanguageCount`

```json
{
  "language": "go",
  "file_count": 42
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `language` | yes | Language tag from `inventory.file.language` |
| `file_count` | yes | Count of files with this language in the repo |

### `GeneratedField`

Optional text that is **not** a pipeline fact — must be labeled so agents do not treat it as indexed evidence.

```json
{
  "text": "Todo API microservice with REST handlers and PostgreSQL persistence.",
  "provenance": "generated"
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `text` | yes | The generated content |
| `provenance` | yes | Always `"generated"` in v0 |

**Rule:** Any field populated by LLM or heuristic summarization (e.g. `inventory.repo.summary`) must use `GeneratedField`, never a bare string presented as fact.

### `FileEntry`

```json
{
  "path": "internal/rest/task_handler.go",
  "language": "go",
  "size_bytes": 4096
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `path` | yes | Repo-relative file path |
| `language` | yes | Language tag |
| `size_bytes` | yes | File size at last index |

### `SymbolMatch`

A symbol row joined to its file path — location facts only, no graph edges.

```json
{
  "location": {
    "file": "internal/rest/task_handler.go",
    "start_line": 36,
    "end_line": 82,
    "symbol": "TaskHandler.CreateTask"
  },
  "name": "CreateTask",
  "kind": "method",
  "qualified_name": "rest.TaskHandler.CreateTask",
  "package_path": "github.com/MarioCarrion/todo-api-microservice-example/internal/rest"
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `location` | yes | File path + line span |
| `name` | yes | Short symbol name |
| `kind` | yes | `SymbolKind` |
| `qualified_name` | no | Fully qualified name when known |
| `package_path` | no | Declaring package/module path |

### `ImportEntry`

One row from `inventory.import_decl` joined to `inventory.file.path`.

```json
{
  "file": "internal/handler/handler.go",
  "imported_path": "github.com/repomagic/eval/fixtures/cross-package-chain/internal/svc",
  "alias": "svc",
  "is_dot": false,
  "is_blank": false,
  "start_line": 4,
  "end_line": 4
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `file` | yes | Repo-relative path of the importing file |
| `imported_path` | yes | Import path string from extract (pre-resolution) |
| `alias` | no | Local alias when present; Go extract may default to the last path segment |
| `is_dot` | yes | Dot import (Go `.`) |
| `is_blank` | yes | Blank identifier import (Go `_`) |
| `start_line` | yes | 1-based start line of the import declaration |
| `end_line` | no | 1-based end line (inclusive) when known |

**Semantics:** Extract facts, not resolved module targets.

### `IndexRunEntry`

One row from `inventory.index_run`.

```json
{
  "id": 42,
  "status": "succeeded",
  "started_at": "2026-08-08T09:55:00Z",
  "finished_at": "2026-08-08T10:00:00Z",
  "error_message": null,
  "is_current": true
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `id` | yes | `inventory.index_run.id` |
| `status` | yes | `IndexStatus`: `running` \| `succeeded` \| `failed` |
| `started_at` | yes | Run start (ISO 8601) |
| `finished_at` | no | Run end; null while `status = running` |
| `error_message` | no | Populated when `status = failed`; omit or null on success |
| `is_current` | yes | `true` when `id` equals `repo.last_successful_index_run_id` |

---

## Tool: `repo_info`

Answer boring factual questions about an indexed repo: where on disk, when last indexed, how many files, what languages.

Maps to ARCHITECTURE example questions: *Where is this repo on disk? When was it last indexed? How many files? What languages?*

### Arguments

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `repo` | string | required | Repo handle (see `RepoRef`) |

### Result

```json
{
  "found": true,
  "local_path": "/Users/dev/eval/fixtures/r2-slice",
  "remote_url": "github.com/MarioCarrion/todo-api-microservice-example",
  "last_indexed_at": "2026-08-08T12:00:00Z",
  "index_status": "succeeded",
  "file_count": 128,
  "languages": [
    { "language": "go", "file_count": 120 },
    { "language": "sql", "file_count": 8 }
  ],
  "summary": {
    "text": "Todo API microservice with REST handlers and PostgreSQL persistence.",
    "provenance": "generated"
  }
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `found` | yes | `false` when repo is not in inventory; other fields omitted or null |
| `local_path` | when found | Absolute filesystem path |
| `remote_url` | no | Git remote if known |
| `last_indexed_at` | when found | `finished_at` of last successful `index_run` (ISO 8601) |
| `index_status` | when found | Status of last successful run |
| `file_count` | when found | Derived count from `inventory.file` |
| `languages` | when found | Per-language file counts, descending by count |
| `summary` | no | Optional `GeneratedField`; omit when not stored |

**Semantics:**

- `found=false`: repo string did not match any `inventory.repo` row. Do not invent defaults.
- `last_indexed_at` is null when repo exists but has no successful index run yet.
- Counts and languages are facts from indexed rows, not estimates.

---

## Tool: `list_files`

List files under a repo-relative path prefix.

Maps to ARCHITECTURE example question: *List files under `internal/handlers/`.*

### Arguments

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `repo` | string | required | Repo handle |
| `path_prefix` | string | required | Repo-relative prefix; forward slashes; trailing `/` optional |
| `limit` | integer | `200` | Maximum files returned |

### Result

```json
{
  "found": true,
  "files": [
    {
      "path": "internal/rest/task_handler.go",
      "language": "go",
      "size_bytes": 4096
    },
    {
      "path": "internal/rest/routes.go",
      "language": "go",
      "size_bytes": 1024
    }
  ]
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `found` | yes | `false` when repo not in inventory |
| `files` | when found | Sorted by `path` ascending; empty array when prefix matches nothing |

**Semantics:**

- Prefix match: `path LIKE path_prefix || '%'` (normalize trailing slash).
- `found=false` when repo unknown; `found=true` with empty `files` when prefix has no matches.
- Does not return file contents or symbol lists — use [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md) or `find_symbol`.

---

## Tool: `find_symbol`

Find symbols by short name with optional kind filter.

Maps to ARCHITECTURE example question: *Where is function `CreateTask`? File path and line number.*

### Arguments

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `repo` | string | required | Repo handle |
| `name` | string | required | Short symbol name (exact match) |
| `kinds` | `SymbolKind[]` | omit = all | Filter by symbol kind; e.g. `["func", "method"]` for functions |
| `limit` | integer | `50` | Maximum matches returned |

### Result

```json
{
  "found": true,
  "matches": [
    {
      "location": {
        "file": "internal/rest/task_handler.go",
        "start_line": 36,
        "end_line": 82,
        "symbol": "TaskHandler.CreateTask"
      },
      "name": "CreateTask",
      "kind": "method",
      "qualified_name": "rest.TaskHandler.CreateTask",
      "package_path": "github.com/MarioCarrion/todo-api-microservice-example/internal/rest"
    }
  ]
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `found` | yes | `false` when repo not in inventory |
| `matches` | when found | Sorted by `location.file` then `location.start_line`; empty when name not found |

**Semantics:**

- Exact match on `inventory.symbol.name` (case-sensitive for Go).
- Default `kinds` filter for “where is function X?”: `["func", "method"]` is a common caller choice but omitting `kinds` returns all kinds.
- Multiple matches are valid (overloaded names, duplicate identifiers across packages).
- Results are **extract facts**, not resolved call targets — use structure tools for callers/callees.

---

## Tool: `list_imports`

List import declarations from the last successful index run, optionally filtered by importing file path prefix.

Maps to ARCHITECTURE Postgres bullet: **Imports / rough occurrences**.

### Arguments

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `repo` | string | required | Repo handle (see `RepoRef`) |
| `path_prefix` | string | `""` | Repo-relative file path prefix; same normalization as `list_files` |
| `limit` | integer | `200` | Maximum import rows returned |

### Result

```json
{
  "found": true,
  "imports": [
    {
      "file": "internal/handler/handler.go",
      "imported_path": "github.com/repomagic/eval/fixtures/cross-package-chain/internal/svc",
      "alias": "svc",
      "is_dot": false,
      "is_blank": false,
      "start_line": 4,
      "end_line": 4
    }
  ]
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `found` | yes | `false` when repo not in inventory |
| `imports` | when found | Sorted by `file` ascending, then `start_line`; empty when no matching imports |

**Semantics:**

- Scope rows to **`repo.last_successful_index_run_id`** — same snapshot as `list_files`, `find_symbol`, and `repo_info` counts.
- Prefix match on **importing file path**: same rules as `list_files`.
- `found=false` when repo unknown; `found=true` with empty `imports` when repo has no successful run yet or prefix matches no imports.
- Does not return resolved call targets or graph edges.

---

## Tool: `list_index_runs`

List index-run history for a repo. Complements `repo_info`, which exposes only the last **successful** run via `last_indexed_at` and `index_status`.

### Arguments

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `repo` | string | required | Repo handle |
| `status` | `IndexStatus` | omit = all | Filter by run status |
| `limit` | integer | `50` | Maximum runs returned |

### Result

```json
{
  "found": true,
  "runs": [
    {
      "id": 11,
      "status": "succeeded",
      "started_at": "2026-08-08T10:00:00Z",
      "finished_at": "2026-08-08T10:00:05Z",
      "error_message": null,
      "is_current": true
    },
    {
      "id": 10,
      "status": "failed",
      "started_at": "2026-08-08T09:50:00Z",
      "finished_at": "2026-08-08T09:50:30Z",
      "error_message": "extract: unsupported language",
      "is_current": false
    }
  ]
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `found` | yes | `false` when repo not in inventory |
| `runs` | when found | Sorted by `started_at` descending; empty when repo has no runs |

**Semantics:**

- `is_current=true` on at most one run (the last **successful** run pointer).
- Failed runs remain in history with `error_message` populated.
- `found=false` when repo unknown; `found=true` with `runs=[]` when repo was never ingested.

---

## Non-goals (this document)

| Deferred to | Topic |
|-------------|-------|
| [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md) | Structure/path tools with confidence |
| [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md) | Zoekt search MCP tool family |
| ~~Later build~~ | ~~Alembic migration, ingest writers~~ → P5 scopes 37, 40 (shipped) |
| ~~P5 scope 42~~ | ~~MCP server handlers + Postgres query layer~~ → [`src/repomagic/inventory/queries.py`](../src/repomagic/inventory/queries.py), MCP in [`src/repomagic/mcp/server.py`](../src/repomagic/mcp/server.py); tests in [`tests/test_mcp_inventory.py`](../tests/test_mcp_inventory.py) |
| ~~P13~~ | ~~`list_imports`, index-run history tools~~ → [P13_INVENTORY_GRAPH_EXTENSIONS.md](./P13_INVENTORY_GRAPH_EXTENSIONS.md); shipped scopes 838–839 |
| Later | Eval suite metadata tools |
| Out of scope | Call edges, confidence tiers, Zoekt hits, barium evidence in inventory responses |

---

## Worked examples

### Example 1 — Control: same-file chain (`ctrl-same-file-chain`)

Fixture: [eval/fixtures/same-file-chain/chain.go](../eval/fixtures/same-file-chain/chain.go)

#### `repo_info` request

```json
{
  "repo": "eval/fixtures/same-file-chain"
}
```

#### `repo_info` response (illustrative)

```json
{
  "found": true,
  "local_path": "/Users/dev/repomagic/eval/fixtures/same-file-chain",
  "remote_url": null,
  "last_indexed_at": "2026-08-08T10:00:00Z",
  "index_status": "succeeded",
  "file_count": 1,
  "languages": [
    { "language": "go", "file_count": 1 }
  ]
}
```

#### `list_files` request

```json
{
  "repo": "eval/fixtures/same-file-chain",
  "path_prefix": "",
  "limit": 50
}
```

#### `list_files` response

```json
{
  "found": true,
  "files": [
    {
      "path": "chain.go",
      "language": "go",
      "size_bytes": 512
    }
  ]
}
```

#### `find_symbol` request (`Entry`)

```json
{
  "repo": "eval/fixtures/same-file-chain",
  "name": "Entry",
  "kinds": ["func"],
  "limit": 10
}
```

#### `find_symbol` response

```json
{
  "found": true,
  "matches": [
    {
      "location": {
        "file": "chain.go",
        "start_line": 6,
        "end_line": 8,
        "symbol": "Entry"
      },
      "name": "Entry",
      "kind": "func",
      "qualified_name": "samefilechain.Entry",
      "package_path": "samefilechain"
    }
  ]
}
```

#### `list_imports` request

```json
{
  "repo": "eval/fixtures/same-file-chain",
  "path_prefix": "",
  "limit": 50
}
```

#### `list_imports` response

```json
{
  "found": true,
  "imports": []
}
```

Honest empty: valid indexed repo with zero import rows in the last successful run.

---

### Example 2 — R2: HTTP create task slice (`r2-slice`)

Fixture slice: [eval/fixtures/r2-slice/](../eval/fixtures/r2-slice/)

#### `repo_info` request

```json
{
  "repo": "MarioCarrion/todo-api-microservice-example@67d0742177b5dbc9ddfcddaf4769d814d8ba0d5d"
}
```

#### `repo_info` response (illustrative)

```json
{
  "found": true,
  "local_path": "/Users/dev/repomagic/eval/fixtures/r2-slice",
  "remote_url": "github.com/MarioCarrion/todo-api-microservice-example",
  "last_indexed_at": "2026-08-08T11:00:00Z",
  "index_status": "succeeded",
  "file_count": 128,
  "languages": [
    { "language": "go", "file_count": 120 },
    { "language": "sql", "file_count": 8 }
  ],
  "summary": {
    "text": "Todo API microservice with REST handlers and PostgreSQL persistence.",
    "provenance": "generated"
  }
}
```

#### `list_files` request

```json
{
  "repo": "eval/fixtures/r2-slice",
  "path_prefix": "internal/rest/",
  "limit": 50
}
```

#### `list_files` response (sample)

```json
{
  "found": true,
  "files": [
    {
      "path": "internal/rest/routes.go",
      "language": "go",
      "size_bytes": 2048
    },
    {
      "path": "internal/rest/task_handler.go",
      "language": "go",
      "size_bytes": 4096
    }
  ]
}
```

#### `find_symbol` request (`CreateTask`)

```json
{
  "repo": "eval/fixtures/r2-slice",
  "name": "CreateTask",
  "kinds": ["func", "method"],
  "limit": 20
}
```

#### `find_symbol` response (illustrative)

```json
{
  "found": true,
  "matches": [
    {
      "location": {
        "file": "internal/rest/task_handler.go",
        "start_line": 36,
        "end_line": 82,
        "symbol": "TaskHandler.CreateTask"
      },
      "name": "CreateTask",
      "kind": "method",
      "qualified_name": "rest.TaskHandler.CreateTask",
      "package_path": "github.com/MarioCarrion/todo-api-microservice-example/internal/rest"
    }
  ]
}
```

Line numbers in R2 examples are approximate for illustration; implementations must match the pinned repo revision.

---

### Example 3 — Cross-package chain (`cross-package-chain`)

Fixture: [eval/fixtures/cross-package-chain/](../eval/fixtures/cross-package-chain/)

File [internal/handler/handler.go](../eval/fixtures/cross-package-chain/internal/handler/handler.go) imports `internal/svc`.

#### `list_imports` request

```json
{
  "repo": "eval/fixtures/cross-package-chain",
  "path_prefix": "internal/handler/",
  "limit": 50
}
```

#### `list_imports` response (illustrative)

```json
{
  "found": true,
  "imports": [
    {
      "file": "internal/handler/handler.go",
      "imported_path": "github.com/repomagic/eval/fixtures/cross-package-chain/internal/svc",
      "alias": "svc",
      "is_dot": false,
      "is_blank": false,
      "start_line": 4,
      "end_line": 4
    }
  ]
}
```

#### `list_index_runs` request

```json
{
  "repo": "eval/fixtures/cross-package-chain",
  "limit": 10
}
```

#### `list_index_runs` response (illustrative, after one successful ingest)

```json
{
  "found": true,
  "runs": [
    {
      "id": 10,
      "status": "succeeded",
      "started_at": "2026-08-08T10:00:00Z",
      "finished_at": "2026-08-08T10:00:05Z",
      "error_message": null,
      "is_current": true
    }
  ]
}
```

---

## Contract violations

The following responses **break** this contract:

1. **Structural smuggling:** returning `Edge`, `confidence`, or `method` fields in inventory tool results.
2. **Search smuggling:** returning Zoekt hit snippets or relevance scores from inventory tools.
3. **Generated-as-fact:** returning `repo.summary` as a plain string without `provenance: "generated"`.
4. **Graph joins required:** inventory answers that require Neo4j traversal to produce (callers, paths, unresolved call sites).
5. **Invented counts:** file or language counts not derived from `inventory.file` rows.
6. **Resolution smuggling (P13):** returning resolved symbol IDs, call targets, or graph edge IDs in import rows.
7. **Snapshot drift (P13):** returning imports from a run other than `last_successful_index_run_id`.
8. **Invented history (P13):** index runs not backed by `inventory.index_run` rows.

Honest empty results are valid: `found=true` with `matches=[]`, `imports=[]`, or `runs=[]` when nothing matches; `found=false` when repo not indexed.

---

## Agent evaluation alignment

Inventory tools complement structure tools in agent workflows:

1. Use `repo_info` to confirm repo is indexed and pick languages before deeper exploration.
2. Use `list_files` to narrow directory scope before Zoekt or graph queries.
3. Use `find_symbol` to locate a symbol's file/line before calling `path` or `callers`.
4. Use `list_imports` after `list_files` to see package dependencies before structure/path queries.
5. Use `list_index_runs` when `repo_info` shows stale or missing data — distinguish never indexed from last run failed.

**Dev harness (P15):** Explorer role uses inventory tools (including `list_imports` and `list_index_runs`). Missing repo rows, empty `find_symbol`, or Postgres errors → Supervisor `inventory` stop + HITL ticket — not a graph miss. See [DEV_HARNESS_LOOP.md](./DEV_HARNESS_LOOP.md).

Implementers should treat **Pydantic models in [`src/repomagic/mcp/inventory_contract.py`](../src/repomagic/mcp/inventory_contract.py) as the field-level source of truth**; this document owns semantics, workflows, and examples. MCP `tools/list` JSON Schema is derived from those models (see [CONTRACT_SOT.md](./CONTRACT_SOT.md)); optional exports live under [`schema/mcp/`](../schema/mcp/).

---

## Changelog

### 0.3.0

- P13 scopes 837–839: `list_imports`, `list_index_runs` shipped — [`src/repomagic/inventory/queries.py`](../src/repomagic/inventory/queries.py), MCP in [`src/repomagic/mcp/server.py`](../src/repomagic/mcp/server.py); tests in [`tests/test_mcp_inventory.py`](../tests/test_mcp_inventory.py), [`tests/test_inventory_mcp_contract.py`](../tests/test_inventory_mcp_contract.py); appetite/cuts in [P13_INVENTORY_GRAPH_EXTENSIONS.md](./P13_INVENTORY_GRAPH_EXTENSIONS.md)

### 0.2.0

- P5 scope 42: MCP server handlers + Postgres query layer shipped — [`src/repomagic/inventory/queries.py`](../src/repomagic/inventory/queries.py), MCP in [`src/repomagic/mcp/server.py`](../src/repomagic/mcp/server.py); tests in [`tests/test_mcp_inventory.py`](../tests/test_mcp_inventory.py)

### 0.1.0

- Initial v0 contract shaped in H2 scope 34 (`Inventory MCP tool contract sketch`)
- Tools: `repo_info`, `list_files`, `find_symbol`
- Shared types, fact vs generated semantics, control + R2 worked examples
