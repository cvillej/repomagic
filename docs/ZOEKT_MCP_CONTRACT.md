# MCP Tool Contract — v0 Search Tools (Zoekt)

## Purpose

Define the **agent-facing MCP tool I/O contract** for v0 Zoekt search tools: `search` and `read_chunk`. Contract shaped in H2 scope 35; Zoekt index deploy, MCP server handlers, and query layer shipped in P5 scope 43 ([`src/repomagic/zoekt/`](../src/repomagic/zoekt/), Docker service in [`docker/compose.yml`](../docker/compose.yml)).

Related docs: [ARCHITECTURE.md](./ARCHITECTURE.md) § Zoekt via MCP, D5; [FAILURE_ANALYSIS.md](./FAILURE_ANALYSIS.md) §1 (search ≠ graph); sibling inventory tools: [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md); sibling structure tools: [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md).

---

## Tool family (v0)

| Tool | Purpose |
|------|---------|
| `search` | Lexical/regex search over one or more indexed repos via a Zoekt-style query string; return ranked hits with repo, location + snippet |
| `read_chunk` | Read a source slice at a file location so agents can inspect search hits |

**Out of scope for this contract:** structure tools (`path`, `callers`, `callees`) → [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md); Postgres inventory MCP → [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md); barium attachment tools; Zoekt index deploy and MCP server wiring.

---

## Shared types

Search tools return **lexical facts** from Zoekt index hits. No confidence tiers, resolution methods, or call edges — those belong to structure tools and the graph store.

### Path and line rules

Shared with [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) and [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md):

| Rule | Detail |
|------|--------|
| File paths | Repo-relative, forward slashes, no leading `./` |
| Line numbers | 1-based, inclusive `end_line` when present |
| Symbol names | Human-readable when known from index metadata; optional on hits |

### `Location`

Same shape as inventory and structure tools — a source span in a repo:

```json
{
  "file": "internal/rest/task_handler.go",
  "start_line": 36,
  "end_line": 36,
  "symbol": "TaskHandler.CreateTask"
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `file` | yes | Repo-relative path |
| `start_line` | yes | 1-based start line of the hit |
| `end_line` | no | 1-based end line (inclusive) |
| `symbol` | no | Symbol name when index metadata provides it |

### `RepoRef`

Search tools accept repo handle(s) as plain string(s). Callers may pass:

- Absolute `local_path` (canonical key), e.g. `/Users/dev/eval/fixtures/r2-slice`
- Suite repo id (eval harness), e.g. `MarioCarrion/todo-api-microservice-example@67d074…`
- Eval fixture path key, e.g. `eval/fixtures/same-file-chain`

The `search` tool accepts **exactly one** of:

| Argument | Use |
|----------|-----|
| `repo` | Single-repo search (backward compatible) |
| `repos` | Multi-repo search — non-empty list of handles |

There is no “search entire index” mode; callers must name repos explicitly.

Implementations resolve handles to indexed trees Zoekt searches. Resolution rules are implementation detail; the contract requires consistent lookup for the same repo across both tools.

`read_chunk` remains single-repo: pass `SearchHit.repo` from a cross-repo search hit.

### Query surface (v0)

The `search` tool accepts a single `query` string. v0 semantics:

| Form | Meaning |
|------|---------|
| Plain text | Literal substring search (case-insensitive unless `case_sensitive=true`) |
| `regex:…` | Regex search; prefix required to opt in |
| `file:path/prefix` | Restrict hits to files under prefix (Zoekt filter syntax) |
| `lang:go` | Restrict hits to language tag when index provides it |

Multiple filters may appear in one query string per Zoekt conventions. Implementations document supported filters at build time; the contract requires honest empty results when filters exclude all hits.

### `SearchHit`

A single lexical match from Zoekt — location + snippet, not a structural claim.

```json
{
  "repo": "eval/fixtures/same-file-chain",
  "location": {
    "file": "chain.go",
    "start_line": 6,
    "end_line": 6,
    "symbol": "Entry"
  },
  "snippet": "func Entry() {",
  "score": 1.0
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `repo` | yes | Repo handle for this hit — pass to `read_chunk` |
| `revision` | no | Git revision (SHA) for this hit — pass to `read_chunk` for revision-consistent reads |
| `location` | yes | File path + line span of the match |
| `snippet` | yes | Matching line or short context (typically one line) |
| `score` | no | Zoekt relevance score when available; higher = better match |

**Rule:** `score` is allowed in search results only. Inventory tools must not return relevance scores (see [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) contract violations).

---

## Tool: `search`

Search one or more indexed repos for definitions, strings, or patterns.

Maps to ARCHITECTURE product requirement: *MCP tools for live search over indexed trees so agents can locate definitions, strings, patterns, and then read chunks.*

### Arguments

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `repo` | string | omit | Single repo handle (see `RepoRef`); mutually exclusive with `repos` |
| `repos` | string[] | omit | Multi-repo handles; mutually exclusive with `repo` |
| `query` | string | required | Zoekt-style query (see query surface) |
| `limit` | integer | `50` | Maximum hits returned |
| `case_sensitive` | boolean | `false` | Case-sensitive literal matching when true |
| `revision` | string | omit | Git SHA or ref to search; omit to use indexed revision (HEAD at index time for git-backed repos) |

**Validation:** exactly one of non-empty `repo` or non-empty `repos`; reject both or neither. `revision` is only valid with single-repo `repo` (not `repos`).

### Result

```json
{
  "found": true,
  "hits": [
    {
      "repo": "eval/fixtures/same-file-chain",
      "location": {
        "file": "chain.go",
        "start_line": 6,
        "end_line": 6,
        "symbol": "Entry"
      },
      "snippet": "func Entry() {",
      "score": 1.0
    }
  ]
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `found` | yes | `false` when search cannot run (see `error`); other fields omitted or empty |
| `hits` | when found | Sorted by relevance descending (then file, then line); empty when query matches nothing |
| `error` | when not found | HITL codes: `repo_not_found`, `not_indexed`, `zoekt_unavailable`, `zoekt_request_failed`, `revision_not_available`, `invalid_revision` |

**Semantics:**

- `found=false` + `error`: do not invent hits; Supervisor opens Zoekt HITL when appropriate ([P12_ZOEKT_HARDENING.md](./P12_ZOEKT_HARDENING.md)).
- `found=true` with `hits=[]`: named repo(s) are searchable but query matched nothing — honest empty (`error` omitted/null).
- Multi-repo (`repos`): if any handle fails resolve → `repo_not_found`; if any named repo is not indexed → `not_indexed` (strict — no partial silent drop).
- Hits are **lexical matches**, not resolved call targets — use structure tools for callers/callees/path.
- Multiple hits for the same symbol name across files are valid (name collisions, generated code).
- Do not upgrade hits to structural edges or confidence tiers in the response.

---

## Tool: `read_chunk`

Read a slice of source file content around a location so agents can inspect a search hit or known line.

### Arguments

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `repo` | string | required | Repo handle |
| `file` | string | required | Repo-relative file path |
| `start_line` | integer | required | 1-based anchor line |
| `end_line` | integer | omit | 1-based end line (inclusive); when omitted, derive from `context_lines` |
| `context_lines` | integer | `5` | Lines of context above and below anchor when `end_line` omitted |
| `max_bytes` | integer | `16384` | Maximum bytes of content returned |
| `revision` | string | omit | Git SHA or ref to read; omit for indexed revision on git-backed repos |

### Result

```json
{
  "found": true,
  "location": {
    "file": "chain.go",
    "start_line": 1,
    "end_line": 13
  },
  "content": "// Package samefilechain is a tiny evaluation control fixture.\n// If path extraction misses Entry → Mid → SinkDB, do not trust other suite scores.\npackage samefilechain\n\n// Entry is the labeled entry point for ctrl-same-file-chain.\nfunc Entry() {\n\tMid()\n}\n\n// Mid is the only intermediate on the control path.\nfunc Mid() {\n\tSinkDB()\n}\n",
  "truncated": false
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `found` | yes | `false` when repo or file not found |
| `location` | when found | Span actually read (may differ from request when clamped to file bounds) |
| `content` | when found | Raw file text for the span; newline-preserving |
| `truncated` | when found | `true` when `max_bytes` cap cut content short |
| `error` | when not found | `repo_not_found`, `file_not_found`, `revision_not_available`, `invalid_revision` |

**Semantics:**

- `found=false` when repo unknown or file path does not exist at the resolved revision (`error` set).
- When `end_line` is omitted, read `[start_line - context_lines, start_line + context_lines]` clamped to file bounds (minimum line 1).
- When a git-backed index exists, content is read via `git show` at the resolved revision — not the working tree.
- When no git revision applies, content is read from the working tree on disk (P16/P17 behavior).
- Does not parse or resolve symbols — use inventory `find_symbol` or structure tools for symbol facts.

---

## Non-goals (this document)

| Deferred to | Topic |
|-------------|-------|
| [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md) | Structure/path tools with confidence |
| [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md) | Postgres symbol/file facts |
| ~~P5 scope 43~~ | ~~Zoekt index deploy, MCP server handlers, query client, Docker service~~ → [`src/repomagic/zoekt/`](../src/repomagic/zoekt/), [`docker/compose.yml`](../docker/compose.yml); tests in [`tests/test_mcp_zoekt.py`](../tests/test_mcp_zoekt.py) |
| ~~P12~~ | ~~Operator hardening + HITL error codes~~ → [P12_ZOEKT_HARDENING.md](./P12_ZOEKT_HARDENING.md) |
| ~~P16~~ | ~~Incremental Zoekt indexing~~ → [P16_INCREMENTAL_ZOEKT.md](./P16_INCREMENTAL_ZOEKT.md) |
| ~~P17 scope 849~~ | ~~Cross-repo search contract~~ → [P17_ZOEKT_CROSS_REPO.md](./P17_ZOEKT_CROSS_REPO.md) |
| ~~P17 scope 967–968~~ | ~~Cross-repo query layer + live proof~~ → [P17_ZOEKT_CROSS_REPO.md](./P17_ZOEKT_CROSS_REPO.md), [`tests/test_zoekt_cross_repo_proof.py`](../tests/test_zoekt_cross_repo_proof.py) |
| ~~P20~~ | ~~Commit-aware search~~ → [P20_ZOEKT_COMMIT_AWARE.md](./P20_ZOEKT_COMMIT_AWARE.md), [`tests/test_zoekt_commit_aware_proof.py`](../tests/test_zoekt_commit_aware_proof.py) |
| Later | Symbol-definition-only mode |
| Out of scope | Call edges, confidence tiers, graph traversal, barium evidence in search responses |

---

## Worked examples

### Example 1 — Control: same-file chain (`ctrl-same-file-chain`)

Fixture: [eval/fixtures/same-file-chain/chain.go](../eval/fixtures/same-file-chain/chain.go)

#### `search` request (literal)

```json
{
  "repo": "eval/fixtures/same-file-chain",
  "query": "func Entry",
  "limit": 10
}
```

#### `search` response

```json
{
  "found": true,
  "hits": [
    {
      "repo": "eval/fixtures/same-file-chain",
      "location": {
        "file": "chain.go",
        "start_line": 6,
        "end_line": 6,
        "symbol": "Entry"
      },
      "snippet": "func Entry() {",
      "score": 1.0
    }
  ]
}
```

#### `search` request (multi-repo)

```json
{
  "repos": [
    "eval/fixtures/same-file-chain",
    "eval/fixtures/cross-package-chain"
  ],
  "query": "func Entry",
  "limit": 20
}
```

Each hit includes `repo` so agents can call `read_chunk` for the correct checkout.

#### `read_chunk` request

```json
{
  "repo": "eval/fixtures/same-file-chain",
  "file": "chain.go",
  "start_line": 6,
  "context_lines": 3
}
```

#### `read_chunk` response

```json
{
  "found": true,
  "location": {
    "file": "chain.go",
    "start_line": 3,
    "end_line": 9
  },
  "content": "package samefilechain\n\n// Entry is the labeled entry point for ctrl-same-file-chain.\nfunc Entry() {\n\tMid()\n}\n\n// Mid is the only intermediate on the control path.\n",
  "truncated": false
}
```

---

### Example 2 — R2: HTTP create task slice (`r2-slice`)

Fixture slice: [eval/fixtures/r2-slice/](../eval/fixtures/r2-slice/)

#### `search` request (string in handler file)

```json
{
  "repo": "eval/fixtures/r2-slice",
  "query": "CreateTask file:internal/rest/",
  "limit": 20
}
```

#### `search` response (sample)

```json
{
  "found": true,
  "hits": [
    {
      "repo": "eval/fixtures/r2-slice",
      "location": {
        "file": "internal/rest/task_handler.go",
        "start_line": 36,
        "end_line": 36,
        "symbol": "TaskHandler.CreateTask"
      },
      "snippet": "func (t *TaskHandler) CreateTask(ctx context.Context, req CreateTaskRequestObject) (CreateTaskResponseObject, error) {",
      "score": 0.95
    }
  ]
}
```

#### `read_chunk` request

```json
{
  "repo": "eval/fixtures/r2-slice",
  "file": "internal/rest/task_handler.go",
  "start_line": 36,
  "end_line": 45
}
```

#### `read_chunk` response (illustrative)

```json
{
  "found": true,
  "location": {
    "file": "internal/rest/task_handler.go",
    "start_line": 36,
    "end_line": 45
  },
  "content": "func (t *TaskHandler) CreateTask(ctx context.Context, req CreateTaskRequestObject) (CreateTaskResponseObject, error) {\n\tvar priority *internal.Priority\n\tif req.Body.Priority != nil {\n\t\tp := internal.Priority(*req.Body.Priority)\n\t\tpriority = &p\n\t}\n\tid, err := t.repo.InsertTask(ctx, req.Body.Title, priority)\n",
  "truncated": false
}
```

Line numbers and snippets in R2 examples are approximate for illustration; implementations must match the pinned repo revision.

---

## Contract violations

The following responses **break** this contract:

1. **Structural smuggling:** returning `Edge`, `confidence`, or `method` fields in search tool results.
2. **Graph implication:** presenting co-occurring search hits as evidence of call-graph reachability.
3. **Inventory smuggling:** returning Postgres symbol rows or index metadata (`file_count`, `languages`) from search tools.
4. **Generated-as-fact:** returning LLM summaries or heuristic narratives as search hits without labeling them as non-index content.
5. **False structural resolution:** upgrading a name match to a resolved callee or caller without structure tools.

Honest empty results are valid: `found=true` with `hits=[]` when query matches nothing; `found=false` when repo not indexed for search.

---

## Agent evaluation alignment

Search tools complement inventory and structure tools in agent workflows:

1. Use `search` to locate strings, patterns, or approximate definitions when exact symbol name is unknown.
2. Use `read_chunk` after `search` to inspect surrounding code before calling `path` or `callers`.
3. Use inventory `find_symbol` when the exact symbol name is known and indexed — faster and deterministic.
4. Use structure tools for multi-hop path claims — never chain search hits as a substitute for `path`.

**Dev harness (P15):** Explorer role uses Zoekt tools only. Empty search, stale index, or read failures → Supervisor `zoekt` stop + HITL ticket — not a graph miss. See [DEV_HARNESS_LOOP.md](./DEV_HARNESS_LOOP.md).

Implementers should treat **Pydantic models in [`src/repomagic/mcp/zoekt_contract.py`](../src/repomagic/mcp/zoekt_contract.py) as the field-level source of truth**; this document owns semantics, workflows, and examples. MCP `tools/list` JSON Schema is derived from those models (see [CONTRACT_SOT.md](./CONTRACT_SOT.md)); optional exports live under [`schema/mcp/`](../schema/mcp/).

---

## Changelog

### 0.5.0

- P20 shipped: optional `revision` on search/read; git-backed indexer + `read_chunk`; live proof [`tests/test_zoekt_commit_aware_proof.py`](../tests/test_zoekt_commit_aware_proof.py) — [P20_ZOEKT_COMMIT_AWARE.md](./P20_ZOEKT_COMMIT_AWARE.md)

### 0.4.0

- P17 scopes 967–968 shipped: multi-repo query layer + MCP `repos=` wiring; live proof [`tests/test_zoekt_cross_repo_proof.py`](../tests/test_zoekt_cross_repo_proof.py) — [P17_ZOEKT_CROSS_REPO.md](./P17_ZOEKT_CROSS_REPO.md)

### 0.3.0

- P17 scope 849: cross-repo search contract — `SearchRequest.repos`, `SearchHit.repo`; commit-aware search cut — [P17_ZOEKT_CROSS_REPO.md](./P17_ZOEKT_CROSS_REPO.md)

### 0.2.0

- P5 scope 43: Zoekt index deploy, MCP server handlers, and query layer shipped — [`src/repomagic/zoekt/`](../src/repomagic/zoekt/), [`docker/compose.yml`](../docker/compose.yml); tests in [`tests/test_mcp_zoekt.py`](../tests/test_mcp_zoekt.py)

### 0.1.0

- Initial v0 contract shaped in H2 scope 35 (`Zoekt MCP tool contract sketch`)
- Tools: `search`, `read_chunk`
- Shared types, lexical vs structural boundary, control + R2 worked examples
