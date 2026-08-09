# Stage IR — Extract Types and Stage Contracts (v0)

## Purpose

Define the **language-agnostic extract IR** and **Parse → Extract → Resolve stage contracts** for v0 of the thin Go path tracer. IR shaped in P3 scope 22; Python stubs shipped in scope 23; executable Go pipeline in scopes 18–24 ([`src/repomagic/stages/`](../src/repomagic/stages/)).

Related docs: [ARCHITECTURE.md](./ARCHITECTURE.md) § Stage boundaries, [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md) (query surface), [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md) (entry/sink candidate records), [FAILURE_ANALYSIS.md](./FAILURE_ANALYSIS.md) (why multi-pass resolution and confidence are mandatory).

---

## Stage pipeline (v0)

```text
Parse → Extract → Resolve → Store (`repomagic.ingest.ingest_repo`) → Query → MCP
```

```mermaid
flowchart LR
  Parse["Parse: ParseUnit"] --> Extract["Extract: ExtractBundle"]
  Extract --> Resolve["Resolve: ResolveResult"]
  Resolve --> Store["Store: ingest_repo"]
  Extract --> Candidates["Entry/Sink candidates"]
```

Downstream stages must not depend on concrete parser types leaking across boundaries. Parse output is opaque to Extract except via a thin `ParseUnit` handle.

---

## Stage contracts (I/O only)

Implementations are swappable behind these contracts. Signatures are conceptual; stub interfaces land in the next P3 scope.

| Stage | Input | Output |
|-------|-------|--------|
| **Parse** | repo-relative file path + source bytes | `ParseUnit` |
| **Extract** | `ParseUnit[]` (one repo index batch) | `ExtractBundle` |
| **Resolve** | `ExtractBundle` | `ResolveResult` |

### Parse

```text
Parse(file_path, source) → ParseUnit
```

Produces an AST (e.g. tree-sitter) and stores it opaquely. Extract reads only the `ParseUnit` handle, not parser-native node types.

### Extract

```text
Extract(parse_units[]) → ExtractBundle
```

Walks parsed files and emits symbols, imports, call sites, and entry/sink **candidates** (per [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md)). Extract does **not** resolve cross-file call targets.

### Resolve

```text
Resolve(bundle) → ResolveResult
```

Multi-pass edge construction with confidence and resolution method. Resolve does **not** invent new entry or sink classifications.

---

## Shared location

Reuse MCP `Location` everywhere a source span is needed:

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
| `end_line` | no | Inclusive end when known |
| `symbol` | no | Human-readable name at location |

---

## Identity rules

All IR records carry stable string ids **within one repo index run**. Prefixes are conventional, not enforced by a store yet:

| Prefix | Entity |
|--------|--------|
| `pkg:` | Package |
| `sym:` | Symbol |
| `imp:` | Import |
| `cs:` | Call site |

Examples: `sym:samefilechain.Entry`, `cs:chain.go:7`, `imp:chain.go:3:database/sql`.

Rules:

1. Ids must be deterministic for the same source tree and pipeline version.
2. `ExtractBundle` records reference each other by id (`enclosing_symbol_id`, `call_site_id`, etc.).
3. MCP tools may accept `Location` until graph ids exist ([MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md) `SymbolRef`).
4. Re-indexing may mint new ids; persistence schema (deferred) will define cross-run stability.

---

## Parse output: `ParseUnit`

Opaque handle from Parse to Extract. Parser implementation details stay inside Parse.

```json
{
  "file": "eval/fixtures/same-file-chain/chain.go",
  "language": "go",
  "parse_unit_id": "pu:eval/fixtures/same-file-chain/chain.go",
  "content_hash": "sha256:…",
  "ast_ref": "internal://ast/pu:eval/fixtures/same-file-chain/chain.go"
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `file` | yes | Repo-relative path |
| `language` | yes | Language id (v0: `go`) |
| `parse_unit_id` | yes | Stable handle for this parse |
| `content_hash` | yes | Hash of source bytes at parse time |
| `ast_ref` | yes | Opaque reference to in-memory or cached AST |

Extract must not read `ast_ref` as a parser-specific type. Only Parse interprets it.

---

## Extract types

### `PackageRef`

Package identity for a file or symbol.

```json
{
  "id": "pkg:samefilechain",
  "name": "samefilechain",
  "module_path": "github.com/repomagic/eval/fixtures/same-file-chain",
  "file": "eval/fixtures/same-file-chain/chain.go"
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `id` | yes | Stable package id |
| `name` | yes | Package clause name |
| `module_path` | no | Go module import path when known |
| `file` | yes | File declaring this package (v0: one package per file set) |

### `Symbol`

Function, method, type, or other named definition.

```json
{
  "id": "sym:samefilechain.Entry",
  "kind": "func",
  "name": "Entry",
  "qualified_name": "samefilechain.Entry",
  "package_id": "pkg:samefilechain",
  "location": { "file": "eval/fixtures/same-file-chain/chain.go", "start_line": 6, "end_line": 8, "symbol": "Entry" },
  "receiver": null,
  "parent_symbol_id": null
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `id` | yes | Stable symbol id |
| `kind` | yes | `func` \| `method` \| `type` \| `var` \| `const` \| `other` |
| `name` | yes | Local name |
| `qualified_name` | no | Package-qualified name when known |
| `package_id` | yes | Owning package |
| `location` | yes | Definition span |
| `receiver` | no | Receiver type name for methods (e.g. `TaskHandler`) |
| `parent_symbol_id` | no | Enclosing type or namespace symbol |

### `Import`

Import declaration binding a file to an external package path.

```json
{
  "id": "imp:internal/rest/task_handler.go:5:github.com/MarioCarrion/todo-api-microservice-example/internal/service",
  "file": "internal/rest/task_handler.go",
  "imported_path": "github.com/MarioCarrion/todo-api-microservice-example/internal/service",
  "alias": "service",
  "is_dot": false,
  "is_blank": false,
  "location": { "file": "internal/rest/task_handler.go", "start_line": 5, "end_line": 5 }
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `id` | yes | Stable import id |
| `file` | yes | File containing the import |
| `imported_path` | yes | Import path string |
| `alias` | no | Local alias when present |
| `is_dot` | yes | Dot import |
| `is_blank` | yes | Blank import |
| `location` | yes | Import span |

### `CallSite`

Unresolved call expression inside an enclosing symbol.

```json
{
  "id": "cs:eval/fixtures/same-file-chain/chain.go:7",
  "file": "eval/fixtures/same-file-chain/chain.go",
  "location": { "file": "eval/fixtures/same-file-chain/chain.go", "start_line": 7, "end_line": 7 },
  "enclosing_symbol_id": "sym:samefilechain.Entry",
  "callee_name": "Mid",
  "selector_parts": null,
  "receiver_expr": null,
  "argument_count": 0,
  "unresolved_placeholder": true
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `id` | yes | Stable call-site id |
| `file` | yes | File containing the call |
| `location` | yes | Call expression span |
| `enclosing_symbol_id` | yes | Symbol containing this call |
| `callee_name` | yes | Identifier or final selector segment |
| `selector_parts` | no | Qualified selector chain (e.g. `["db", "Queries", "InsertTask"]`) |
| `receiver_expr` | no | Raw receiver text when useful for resolve (e.g. `h.service`) |
| `argument_count` | no | Arity hint |
| `unresolved_placeholder` | yes | `true` until Resolve binds a target |

For import-qualified calls, `selector_parts` and `receiver_expr` guide Resolve; Extract still sets `unresolved_placeholder: true`.

### Entry and sink candidates

**Not redefined here.** Extract emits records exactly as specified in [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md):

- Candidate entry record (`kind`, `location`, `heuristic`, `discovery_confidence`, …)
- Candidate sink record (`kind`, `location`, `heuristic`, `discovery_confidence`, …)

Each candidate must also carry:

| Field | Required | Description |
|-------|----------|-------------|
| `symbol_id` | yes when applicable | Link to the classified `Symbol` |
| `call_site_id` | no | When classification targets a call site (e.g. sql exec) rather than a symbol definition |

Discovery confidence (`confident` \| `hypothesis`) is **independent** from edge confidence in Resolve.

### `ExtractBundle`

Aggregate output of Extract for one index batch.

```json
{
  "repo_key": "eval/fixtures/same-file-chain",
  "packages": [ /* PackageRef[] */ ],
  "symbols": [ /* Symbol[] */ ],
  "imports": [ /* Import[] */ ],
  "call_sites": [ /* CallSite[] */ ],
  "entry_candidates": [ /* per ENTRY_SINK_DISCOVERY */ ],
  "sink_candidates": [ /* per ENTRY_SINK_DISCOVERY */ ],
  "field_bindings": [ /* FieldBinding[] */ ]
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `repo_key` | yes | Local path or suite repo id |
| `packages` | yes | All packages seen |
| `symbols` | yes | All extracted symbols |
| `imports` | yes | All import declarations |
| `call_sites` | yes | All call expressions |
| `entry_candidates` | yes | May be empty |
| `sink_candidates` | yes | May be empty |
| `field_bindings` | yes | May be empty; constructor wiring for interface fields |

### `FieldBinding`

Resolved binding from thin constructor wiring (`New*` + same-function DI). Resolve consumes these to emit confident `import_resolved` hops on interface-typed fields without name-only matching.

```json
{
  "owner_package_id": "pkg:github.com/MarioCarrion/todo-api-microservice-example/internal/rest",
  "owner_type": "TaskHandler",
  "field_name": "svc",
  "concrete_package_id": "pkg:github.com/MarioCarrion/todo-api-microservice-example/internal/service",
  "concrete_type": "Task",
  "is_pointer": true,
  "evidence": {
    "constructor_symbol_id": "sym:rest.NewTaskHandler",
    "wiring_call_site_id": "cs:cmd/rest-server/main.go:12",
    "import_id": "imp:cmd/rest-server/main.go:6:github.com/MarioCarrion/todo-api-microservice-example/internal/service",
    "note": "Constructor wiring: svc bound to Task via NewTaskHandler"
  }
}
```

### `ConstructorFieldMap`

Internal extract artifact: maps a `New*` parameter index to an owner struct field (from composite literal return). Merged into `field_bindings` when wiring calls supply a unique concrete type.

---

## Resolve types

Confidence and resolution method reuse MCP enums ([MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md)):

- **Confidence:** `confident` \| `hypothesis`
- **Method:** `same_file_ast` \| `import_resolved` \| `name_heuristic` \| `unresolved`

### `EdgeEvidence`

Provenance stub for v0. Required on every `ResolvedEdge`; richer evidence records are sketched in [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md) (H2 scope 33: Postgres `provenance` + Neo4j `evidence_id` join).

```json
{
  "call_site_id": "cs:eval/fixtures/same-file-chain/chain.go:7",
  "import_id": null,
  "note": "Callee Mid defined in same file, same package"
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `call_site_id` | yes | Source call site |
| `import_id` | no | Import binding used for cross-package resolution |
| `note` | no | Human/debug explanation |

### `ResolvedEdge`

Directed call edge after resolution.

```json
{
  "from_symbol_id": "sym:samefilechain.Entry",
  "to_symbol_id": "sym:samefilechain.Mid",
  "call_site_id": "cs:eval/fixtures/same-file-chain/chain.go:7",
  "confidence": "confident",
  "method": "same_file_ast",
  "evidence": {
    "call_site_id": "cs:eval/fixtures/same-file-chain/chain.go:7",
    "import_id": null,
    "note": "Same-file AST match on identifier Mid"
  }
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `from_symbol_id` | yes | Caller symbol |
| `to_symbol_id` | yes | Callee symbol |
| `call_site_id` | yes | Originating call site |
| `confidence` | yes | Edge confidence tier |
| `method` | yes | How the edge was resolved |
| `evidence` | yes | Provenance stub (see above) |

Query/MCP layers map `ResolvedEdge` + symbol locations to MCP `Edge` shapes.

### `UnresolvedCall`

Call site with no acceptable target binding.

```json
{
  "call_site_id": "cs:internal/rest/task_handler.go:52",
  "reason": "framework_opaque",
  "candidates_considered": 0
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `call_site_id` | yes | Unresolved call site |
| `reason` | yes | `no_candidate` \| `ambiguous` \| `framework_opaque` \| `other` |
| `candidates_considered` | no | Count of weak matches rejected |

Reasons:

| Reason | When |
|--------|------|
| `no_candidate` | No symbol matches name/import binding |
| `ambiguous` | Multiple equally plausible targets (e.g. name collision across packages) |
| `framework_opaque` | Router/DI/middleware indirection not modeled in v0 |
| `other` | Catch-all; document in `note` when present |

### `ResolveResult`

```json
{
  "edges": [ /* ResolvedEdge[] */ ],
  "unresolved": [ /* UnresolvedCall[] */ ]
}
```

Every `CallSite` with `unresolved_placeholder: true` in the input bundle should appear either as a `ResolvedEdge` target or in `unresolved` after Resolve completes.

---

## Mapping to MCP types

| IR | MCP (query surface) |
|----|---------------------|
| `Symbol.location` | `Location`, `SymbolRef.location` |
| `ResolvedEdge` + symbol lookup | `Edge` (`from`, `to`, `confidence`, `method`, `call_site`) |
| `UnresolvedCall` + call site lookup | `unresolved[]` in `path` / `callers` / `callees` |
| Entry/sink candidates | Terminal sinks and path entry selection ([ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md)) |

MCP never exposes raw `ExtractBundle` or parser handles.

---

## Worked example 1 — Control fixture (same-file)

Fixture: [eval/fixtures/same-file-chain/chain.go](../eval/fixtures/same-file-chain/chain.go)

Source:

```go
func Entry() { Mid() }
func Mid() { SinkDB() }
func SinkDB() {}
```

### Extract (abbreviated)

```json
{
  "repo_key": "eval/fixtures/same-file-chain",
  "packages": [{ "id": "pkg:samefilechain", "name": "samefilechain", "module_path": "github.com/repomagic/eval/fixtures/same-file-chain", "file": "eval/fixtures/same-file-chain/chain.go" }],
  "symbols": [
    { "id": "sym:samefilechain.Entry", "kind": "func", "name": "Entry", "qualified_name": "samefilechain.Entry", "package_id": "pkg:samefilechain", "location": { "file": "eval/fixtures/same-file-chain/chain.go", "start_line": 6, "end_line": 8, "symbol": "Entry" } },
    { "id": "sym:samefilechain.Mid", "kind": "func", "name": "Mid", "qualified_name": "samefilechain.Mid", "package_id": "pkg:samefilechain", "location": { "file": "eval/fixtures/same-file-chain/chain.go", "start_line": 11, "end_line": 13, "symbol": "Mid" } },
    { "id": "sym:samefilechain.SinkDB", "kind": "func", "name": "SinkDB", "qualified_name": "samefilechain.SinkDB", "package_id": "pkg:samefilechain", "location": { "file": "eval/fixtures/same-file-chain/chain.go", "start_line": 16, "end_line": 16, "symbol": "SinkDB" } }
  ],
  "imports": [],
  "call_sites": [
    { "id": "cs:eval/fixtures/same-file-chain/chain.go:7", "file": "eval/fixtures/same-file-chain/chain.go", "location": { "file": "eval/fixtures/same-file-chain/chain.go", "start_line": 7, "end_line": 7 }, "enclosing_symbol_id": "sym:samefilechain.Entry", "callee_name": "Mid", "argument_count": 0, "unresolved_placeholder": true },
    { "id": "cs:eval/fixtures/same-file-chain/chain.go:12", "file": "eval/fixtures/same-file-chain/chain.go", "location": { "file": "eval/fixtures/same-file-chain/chain.go", "start_line": 12, "end_line": 12 }, "enclosing_symbol_id": "sym:samefilechain.Mid", "callee_name": "SinkDB", "argument_count": 0, "unresolved_placeholder": true }
  ],
  "entry_candidates": [{
    "symbol_id": "sym:samefilechain.Entry",
    "kind": "function",
    "location": { "file": "eval/fixtures/same-file-chain/chain.go", "start_line": 6, "symbol": "Entry" },
    "heuristic": "function_entry_by_name",
    "discovery_confidence": "hypothesis"
  }],
  "sink_candidates": [{
    "symbol_id": "sym:samefilechain.SinkDB",
    "kind": "db",
    "location": { "file": "eval/fixtures/same-file-chain/chain.go", "start_line": 16, "symbol": "SinkDB" },
    "heuristic": "db_sink_by_name",
    "discovery_confidence": "hypothesis"
  }]
}
```

### Resolve (abbreviated)

```json
{
  "edges": [
    {
      "from_symbol_id": "sym:samefilechain.Entry",
      "to_symbol_id": "sym:samefilechain.Mid",
      "call_site_id": "cs:eval/fixtures/same-file-chain/chain.go:7",
      "confidence": "confident",
      "method": "same_file_ast",
      "evidence": { "call_site_id": "cs:eval/fixtures/same-file-chain/chain.go:7", "import_id": null, "note": "Same-file identifier Mid" }
    },
    {
      "from_symbol_id": "sym:samefilechain.Mid",
      "to_symbol_id": "sym:samefilechain.SinkDB",
      "call_site_id": "cs:eval/fixtures/same-file-chain/chain.go:12",
      "confidence": "confident",
      "method": "same_file_ast",
      "evidence": { "call_site_id": "cs:eval/fixtures/same-file-chain/chain.go:12", "import_id": null, "note": "Same-file identifier SinkDB" }
    }
  ],
  "unresolved": []
}
```

If this fixture produces empty `edges` or confident false edges, do not trust other suite scores ([EVALUATION_CASES.md](./EVALUATION_CASES.md) control case).

---

## Worked example 2 — R2-shaped import-qualified call (abbreviated)

Case: `r2-http-create-task-db` — repository layer `postgresql.Task.Create` → `db.Queries.InsertTask` (pinned repo `67d0742…`).

Illustrates **strict import-aware** resolution at scope 19 plus **thin constructor wiring** at scope 24: methods on fields typed with imported concrete types (`*db.Queries`) resolve via import proof; interface-field hops such as `t.svc.Create` resolve when `cmd/rest-server` wiring binds `TaskHandler.svc` → `service.Task` (fixture extension under [`eval/fixtures/r2-slice/`](../eval/fixtures/r2-slice/)).

### Extract fragment

```json
{
  "imports": [{
    "id": "imp:internal/postgresql/task.go:12:github.com/MarioCarrion/todo-api-microservice-example/internal/postgresql/db",
    "file": "internal/postgresql/task.go",
    "imported_path": "github.com/MarioCarrion/todo-api-microservice-example/internal/postgresql/db",
    "alias": "db",
    "is_dot": false,
    "is_blank": false,
    "location": { "file": "internal/postgresql/task.go", "start_line": 12, "end_line": 12 }
  }],
  "call_sites": [{
    "id": "cs:internal/postgresql/task.go:47",
    "file": "internal/postgresql/task.go",
    "location": { "file": "internal/postgresql/task.go", "start_line": 47, "end_line": 47 },
    "enclosing_symbol_id": "sym:postgresql.Task.Create",
    "callee_name": "InsertTask",
    "selector_parts": ["t", "q", "InsertTask"],
    "receiver_expr": "t.q",
    "argument_count": 2,
    "unresolved_placeholder": true
  }]
}
```

### Resolve fragment

```json
{
  "edges": [{
    "from_symbol_id": "sym:postgresql.Task.Create",
    "to_symbol_id": "sym:db.Queries.InsertTask",
    "call_site_id": "cs:internal/postgresql/task.go:47",
    "confidence": "confident",
    "method": "import_resolved",
    "evidence": {
      "call_site_id": "cs:internal/postgresql/task.go:47",
      "import_id": "imp:internal/postgresql/task.go:12:github.com/MarioCarrion/todo-api-microservice-example/internal/postgresql/db",
      "note": "Field q typed *db.Queries; method InsertTask on imported db package"
    }
  }, {
    "from_symbol_id": "sym:rest.TaskHandler.CreateTask",
    "to_symbol_id": "sym:service.Task.Create",
    "call_site_id": "cs:internal/rest/task_handler.go:47",
    "confidence": "confident",
    "method": "import_resolved",
    "evidence": {
      "call_site_id": "cs:internal/rest/task_handler.go:47",
      "import_id": null,
      "note": "Constructor wiring: field svc bound to Task; method Create on .../internal/service.Task"
    }
  }],
  "unresolved": []
}
```

When wiring files are omitted from the index batch, the handler hop remains in `unresolved` (`framework_opaque` for `TaskService`) while same-name `name_heuristic` hypothesis edges may also be emitted — see [`tests/test_r2_import_edges.py`](../tests/test_r2_import_edges.py).

Name-only matches across packages without import proof must use `method: name_heuristic` and `confidence: hypothesis`, or remain in `unresolved` with reason `ambiguous` ([FAILURE_ANALYSIS.md](./FAILURE_ANALYSIS.md) § Pure tree-sitter name matching). Implemented in [`src/repomagic/stages/go/resolve.py`](../src/repomagic/stages/go/resolve.py) (P3 scope 25).

---

## Non-goals (this document)

| Deferred to | Topic |
|-------------|-------|
| ~~P3 scope 23~~ | ~~Go/Python stub interfaces~~ → implemented in Python at [`src/repomagic/stages/`](../src/repomagic/stages/) |
| P3 scope 18 | ~~Same-file green~~ → [`src/repomagic/stages/go/`](../src/repomagic/stages/go/) |
| P3 scopes 19–21 | ~~Import-aware R2 edges~~ (scope 19), ~~entry/sink labels~~ (scope 20), ~~MCP query + server~~ (scope 21: [`src/repomagic/query/`](../src/repomagic/query/), [`src/repomagic/mcp/server.py`](../src/repomagic/mcp/server.py)) |
| ~~P3 scope 25~~ | ~~Hypothesis `name_heuristic` edges~~ → [`src/repomagic/stages/go/resolve.py`](../src/repomagic/stages/go/resolve.py) |
| ~~P4~~ | ~~FastAPI / Python extract types~~ → [`src/repomagic/stages/python/`](../src/repomagic/stages/python/) |
| ~~P18~~ | ~~Java / Spring extract + resolve~~ → [`src/repomagic/stages/java/`](../src/repomagic/stages/java/); constructor `FieldBinding` in [`wiring.py`](../src/repomagic/stages/java/wiring.py) |
| ~~H2~~ | ~~Graph persistence schema, Postgres product inventory~~ → [GRAPH_SCHEMA.md](./GRAPH_SCHEMA.md), [INVENTORY_SCHEMA.md](./INVENTORY_SCHEMA.md) |
| Later | Barium enrichment, numeric confidence scores, JSON Schema files (cut from P13) |

---

## Done-when (this document)

Implementers of Parse, Extract, and Resolve stubs can:

1. Implement `ParseUnit` without leaking parser types to Extract.
2. Emit an `ExtractBundle` with symbols, imports, call sites, and entry/sink candidates linked by id.
3. Produce `ResolveResult` edges with confidence, method, and evidence on every resolved call.
4. Leave call sites in `unresolved` with a closed reason when resolution fails honestly.
5. Map resolved output to MCP `Edge` and `Location` without inventing ad-hoc fields.
6. Run the control fixture in [`tests/test_same_file_control.py`](../tests/test_same_file_control.py) and get Entry → Mid → SinkDB as two `same_file_ast` confident edges.

---

## Changelog

### 0.2.5

- P18 scope 956: Java Spring constructor `FieldBinding` in [`src/repomagic/stages/java/wiring.py`](../src/repomagic/stages/java/wiring.py); resolve consults bindings for interface-typed fields; R4 path proof — [P18_PATH_FIDELITY.md](./P18_PATH_FIDELITY.md).

### 0.2.4

- P8 scope 87: `StubParser` / `StubExtractor` / `StubResolver` remain in [`src/repomagic/stages/stubs.py`](../src/repomagic/stages/stubs.py) for fail-closed protocol checks; not re-exported from public [`repomagic.stages`](../src/repomagic/stages/__init__.py).

### 0.2.3

- P3 scope 25: hypothesis `name_heuristic` edges in [`src/repomagic/stages/go/resolve.py`](../src/repomagic/stages/go/resolve.py); unwired interface calls stay in `unresolved` while name-only matches emit `confidence: hypothesis`.

### 0.2.2

- P3 scope 24: `FieldBinding` / `ConstructorFieldMap` on extract IR; thin `New*` + cmd wiring in [`src/repomagic/stages/go/wiring.py`](../src/repomagic/stages/go/wiring.py); R2 worked example updated for wired handler hop.

### 0.2.1

- P3 scope 18: executable same-file pipeline (`GoParser`, `GoExtractor`, `SameFileResolver`) at [`src/repomagic/stages/go/`](../src/repomagic/stages/go/); control fixture green in tests.

### 0.2.0

- P3 scope 23: Python stub interfaces and IR models at [`src/repomagic/stages/`](../src/repomagic/stages/) (`Parser`, `Extractor`, `Resolver` protocols; `Stub*` raise `NotImplementedError`; `to_mcp_edge` helper). Go remains the v0 **analysis** target, not the implementation language.

### 0.1.0

- Initial shaping doc (P3 scope 22): Parse/Extract/Resolve contracts, extract IR types, resolve provenance stub, control + R2 abbreviated examples
