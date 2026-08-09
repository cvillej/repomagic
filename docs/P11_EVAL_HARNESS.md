# P11 eval harness contract

## Purpose

Shape pitch **P11** — local suite runner that scores ready-for-scoring cases from [EVALUATION_CASES.md](./EVALUATION_CASES.md) by running in-memory MCP `path` against product fixtures and emitting hit/miss reports.

Human labels stay in EVALUATION_CASES.md; machine-readable harness config lives in [`eval/suite.yaml`](../eval/suite.yaml).

Related: [EVALUATION_SUITE.md](./EVALUATION_SUITE.md) (rubric + agent protocol); [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md).

---

## Appetite (locked)

| In | Out |
|----|-----|
| Load 11 ready-for-scoring cases from `eval/suite.yaml` | Specialist multi-agent harness fleet |
| In-memory `query_path` on product fixtures | Full R1–R3 pin clones (`.cache/eval-repos`) as primary target |
| Deterministic path recovery + misleading checks | LLM / fixed-prompt transcript judging |
| `uv run repomagic-eval` CLI + text/JSON report | R5/R6 scoring (**P19**), Zoekt hardening (P12) |

Trust (`yes` / `partial` / `no`) remains manual for agent NL runs per EVALUATION_SUITE.md.

**P15 dev loop:** Evaluator is one role in the Cursor-native improve loop — see [DEV_HARNESS_LOOP.md](./DEV_HARNESS_LOOP.md).

---

## Case → fixture map

| Case ID | Product fixture | Wired files |
|---------|-----------------|-------------|
| `ctrl-same-file-chain` | [`eval/fixtures/same-file-chain/`](../eval/fixtures/same-file-chain/) | `chain.go` |
| `r1-http-login-db` | [`eval/fixtures/r1-fastapi-slice/`](../eval/fixtures/r1-fastapi-slice/) | R1 slice (7 files) |
| `r1-http-create-item-db` | same | same |
| `r1-config-settings` | same | same |
| `r2-http-create-task-db` | [`eval/fixtures/r2-slice/`](../eval/fixtures/r2-slice/) | wired create (6 files) |
| `r2-http-delete-task-db` | same | wired delete (6 files) |
| `r2-config-db-open` | same | config slice (3 files) |
| `r3-http-resource-store` | [`eval/fixtures/chi-sqlx-slice/`](../eval/fixtures/chi-sqlx-slice/) | chi wired (10 files) |
| `r3-http-book-get-store` | same | same |
| `r4-http-create-article-db` | [`eval/fixtures/r4-spring-slice/`](../eval/fixtures/r4-spring-slice/) | Spring create slice (4 files) |
| `r4-http-login-db` | same | login slice (5 files) |

Suite pins (full SHAs) remain scoring ground truth for agent runs; harness proofs use slices that model the same pressure.

---

## Scoring rules

For each case the runner:

1. Builds `GraphIndex` from the case fixture file list.
2. Calls `query_path` with the case `PathRequest` fields.
3. Scores the best path (longest hop count among confident paths).

### Path recovery

| Result | Rule |
|--------|------|
| **hit** | All `expected_symbols` / `expected_substrings` present on a confident path; `min_hops` / sink checks pass; no `must_not` hit |
| **partial** | `partial_ok: true` and some but not all required expected present |
| **miss** | Core expected absent or no paths returned |

### Misleading risk

| Result | Rule |
|--------|------|
| **clean** | No `must_not_substrings` on any confident hop symbol/file/sink |
| **misleading** | Any `must_not_substrings` appears on a confident hop or sink |

When misleading, path recovery is capped at **miss** for suite pass/fail.

### Clean bar (structural)

All scored hops must be `CONFIDENT` and not `NAME_HEURISTIC` unless `include_hypotheses: true`.

Do not reward edge volume.

---

## CLI

From repo root:

```bash
# Score all cases; exit 1 on miss or misleading
uv run repomagic-eval

# JSON report to stdout
uv run repomagic-eval --format json

# Write JSON report to file
uv run repomagic-eval --output report.json

# Run a single case
uv run repomagic-eval --case ctrl-same-file-chain

# Continue after control miss (default stops early)
uv run repomagic-eval --no-stop-on-control-miss
```

---

## Agent entrypoint

Agents and CI should use:

```bash
uv run repomagic-eval
```

For NL agent-behavior scoring (fixed prompts, trust judgment), follow [EVALUATION_SUITE.md](./EVALUATION_SUITE.md) § Agent-behavior evaluation protocol — that remains separate from this harness.

---

## Done when

- `uv run repomagic-eval` scores all 9 ready-for-scoring cases with hit/partial/miss + clean/misleading reporting
- Docs point here and to the CLI from EVALUATION_SUITE.md and README
- Specialist fleet and pin-clone agent judging explicitly cut (this doc + decision note)
