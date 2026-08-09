# Dev harness loop (P15)

## Purpose

Shape pitch **P15** — a **development-only** improve loop for repomagic (especially the graph). Cursor agents run fixed roles, write typed JSON handoffs, and a Supervisor routes the next step or **HITL** when Zoekt or Postgres/inventory is deficient.

This is **not** product UX. Product MCP stays tool-oriented with explicit confidence ([ARCHITECTURE.md](./ARCHITECTURE.md) D4).

Related: [P11_EVAL_HARNESS.md](./P11_EVAL_HARNESS.md) (structural Evaluator); [EVALUATION_SUITE.md](./EVALUATION_SUITE.md) (agent protocol + trust); [ZOEKT_MCP_CONTRACT.md](./ZOEKT_MCP_CONTRACT.md); [INVENTORY_MCP_CONTRACT.md](./INVENTORY_MCP_CONTRACT.md).

---

## Harness vs product

| Harness (P15) | Product runtime |
|---------------|-----------------|
| Improve Extract/Resolve/graph via suite pressure | Answer agent path questions via MCP |
| Multi-role Cursor workflow + artifacts | Single MCP tool calls |
| Supervisor + HITL on infra gaps | No orchestration layer |
| Optional human trust on NL answers | Confident vs hypothesis on structure |

---

## Roles (v0)

| Role | Allowed tools | Output artifact |
|------|---------------|-----------------|
| **Explorer** | Zoekt `search`, `read_chunk`; inventory `repo_info`, `list_files`, `find_symbol`, `list_imports`, `list_index_runs` | `exploration.json` |
| **Querier** | Structure MCP / in-memory `query_path` only | `query.json` |
| **Evaluator** | `uv run repomagic-eval --case <id>` | `evaluation.json` |
| **Supervisor** | Read artifacts only; `repomagic-harness classify` / `validate` | `supervisor.json`, optional `hitl_ticket.json` |

**Labeler** is human/HITL only in v0 (no Labeler agent). Suite labels stay in [EVALUATION_CASES.md](./EVALUATION_CASES.md).

Cursor rules: [`.cursor/rules/harness-explorer.mdc`](../.cursor/rules/harness-explorer.mdc), [`harness-querier.mdc`](../.cursor/rules/harness-querier.mdc), [`harness-evaluator.mdc`](../.cursor/rules/harness-evaluator.mdc), [`harness-supervisor.mdc`](../.cursor/rules/harness-supervisor.mdc).

---

## Run layout

```text
eval/harness/runs/<run_id>/
  meta.json           # run_id, case_id, suite_version, started_at
  exploration.json
  query.json
  evaluation.json
  supervisor.json
  hitl_ticket.json    # only when stop_code requires HITL
```

Create a run:

```bash
uv run repomagic-harness new-run --case ctrl-same-file-chain
```

Validate a completed chain:

```bash
uv run repomagic-harness validate eval/harness/runs/<run_id>
uv run repomagic-harness status eval/harness/runs/<run_id>
```

Example dry-run: [`eval/harness/examples/control-hit/`](../eval/harness/examples/control-hit/).

---

## Stop codes

| Code | Meaning | Next action |
|------|---------|-------------|
| `ok` | Case structurally hit+clean; trust HITL satisfied if checked | Done or next case |
| `graph` | Infra OK; path recovery miss/misleading | Fix Extract/Resolve; restart from **Querier** |
| `zoekt` | Search/index/read failure blocks exploration | **HITL** → fix Zoekt; restart from **Explorer** |
| `inventory` | Postgres inventory/repo/symbol failure | **HITL** → fix inventory/ingest; restart from **Explorer** |
| `label` | Label or trust ambiguity needs human | **HITL** relabel or trust sign-off |
| `ambiguous` | Conflicting signals; supervisor cannot route safely | Human triage |

**Rule:** Do not classify Zoekt/Postgres tool failures as `graph`. Explorer `blockers[]` and Supervisor must agree.

Supervisor may use:

```bash
uv run repomagic-harness classify eval/harness/runs/<run_id>
```

---

## HITL (Zoekt + Postgres/inventory)

When `stop_code` is `zoekt`, `inventory`, or `label`, the loop **halts**. Write `hitl_ticket.json` from templates under [`eval/harness/templates/`](../eval/harness/templates/).

### Ticket fields

| Field | Description |
|-------|-------------|
| `kind` | `zoekt` \| `inventory` \| `label` |
| `severity` | `blocker` (default for infra) |
| `case_id` | Suite case under test |
| `symptom` | What failed (one sentence) |
| `tool` | MCP tool or CLI that failed |
| `repro` | Steps to reproduce |
| `evidence_paths` | Relative paths to exploration/query artifacts |

### Zoekt HITL examples

- Search returns empty for known symbol → `zoekt`, not `graph`
- Wrong revision / repo not indexed → `zoekt`
- `read_chunk` 404 or stale shard → `zoekt`

### Inventory HITL examples

- `repo_info` missing after ingest → `inventory`
- `find_symbol` empty but Zoekt finds text → `inventory` (symbolization gap)
- Postgres connection / migration failure → `inventory`

### Resume rules

| After fix | Restart from |
|-----------|--------------|
| Zoekt / index / search deploy | Explorer |
| Ingest / inventory schema / symbol row | Explorer |
| Extract / Resolve / graph logic | Querier |
| Label or trust only | Evaluator (or human sign-off) |

HITL tickets feed Shape Up evidence for **P12** (Zoekt) and **P13** (inventory)—do not silently retry without fixing root cause.

---

## Loop (charter alignment)

```text
Explorer → Querier → Evaluator → Supervisor
  → ok: done / next case
  → graph: fix graph stages → Querier
  → zoekt|inventory|label: HITL ticket → fix → Explorer (or Evaluator)
```

Record iterations per [CHARTER.md](./CHARTER.md) § Required record for each iteration when graph changes land.

---

## Relation to other pitches

| Pitch | Role |
|-------|------|
| **P11** | Evaluator structural half (`repomagic-eval`) |
| **P12** | Zoekt operator hardening (runbook + MCP `error` codes) — [P12_ZOEKT_HARDENING.md](./P12_ZOEKT_HARDENING.md) |
| **P13** | Inventory/graph extensions (after P12 in Shape Up conveyor) |
| **P14** | Multi-lang endgame plan + R4–R6 lock |
| **P18** | Java language pack + R4 suite |
| **P19** | TS/JS pack + name-collision |
| **P16** | Incremental Zoekt indexing |
| **P17** | Cross-repo / commit-aware search |

**Cuts (P15):** Labeler agent, LLM auto-patch of Extract/Resolve, product multi-agent answers, barium (killed), P12 implementation inside this bet.

---

## Done when

- Contract + templates + example run committed
- `repomagic-harness validate` passes on example
- Cursor rules installed; AGENT_NOTES points here
- One dry-run demonstrates `ok` stop on control case
