# MVP wedge (H1)

Current build focus before dual-store, Zoekt product MCP, or barium. This doc aligns charter and architecture with what we are building **now**. Living project plan: `uv run repomagic-shapeup status`.

## Wedge summary

Build a **thin local path tracer** that answers HTTP handler → DB/config reachability on **real Go repos first**, with honest confidence labels and a scored evaluation suite.

| In scope (H1) | Out of scope (defer) |
|---------------|----------------------|
| Eval suite ready-for-scoring (R1–R3 pinned, hand-labeled) | Postgres product inventory schema |
| Parse → extract → import-aware resolve → persist | Zoekt as product MCP |
| MCP `path` / `callers` with confident vs hypothesis | Barium runtime tracing |
| Go layered HTTP→DB (R2, R3) | FastAPI framework pack (P4, after Go) |
| Same-file control + name-collision guard | Incremental index at scale |
| Agent-behavior eval protocol (fixed prompts) | Multi-language parity |

## Languages and frameworks

**v0:** Go only — layered HTTP → service → repository/DB (R2, R3).

**v1 follow-on:** Python FastAPI (R1) after Go cases hit+clean or honest unresolved.

**Later:** Express/RealWorld (R4/R5), dual store, Zoekt MCP (H2).

## Kill criteria (circuit breakers)

Stop and reshape (do not extend the bet) if:

1. **After 6 weeks on P3:** labeled Go HTTP→DB case is still `miss` or `misleading` (high-confidence false edges), not `partial`+`clean`.
2. **Resolution approach:** >30% of important call sites on R2 create-task path remain unresolved with no credible import-aware fix in one iteration cycle.
3. **False confidence:** any `must_not` case from the suite fires with high-confidence edges twice in a row after a fix attempt.
4. **Scope creep:** building Postgres inventory, Zoekt, or barium before P3 suite pressure explicitly demands it.

On kill: record decision in Shape Up, narrow scope or pivot resolution strategy, re-pitch at betting table.

## Entry and sink discovery (v0)

Until a full framework pack exists:

- **Entries:** HTTP handlers via route registration heuristics (Go `http.Handle`, Chi/mux patterns) + manual suite labels.
- **Sinks:** string/heuristic patterns for DB (`Query`, `Exec`, `sqlx`, store methods) and config (`os.Getenv`, config structs); always label confidence.
- **Suite labels** are ground truth for eval; product heuristics must converge toward them, not replace hand labels in v0.

Structure tool I/O: [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md). Entry/sink discovery model: [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md).

## MCP tools (v0 minimum)

| Tool | Purpose |
|------|---------|
| `path` | Entry → sinks with hops + confidence |
| `callers` / `callees` | Structural neighborhood, filter by min confidence |

Response contract: separate `confident` vs `hypothesis`; include file, line, method — see [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md).

## Success for the wedge

On the evaluation suite, for R2/R3 Go HTTP→DB cases:

- Path recovery: `hit` or honest `partial` (gaps visible, not hidden)
- Misleading risk: `clean`
- Trust: senior engineer would use as primary exploration for that path class

## Deferrals documented in architecture

Full dual-store (ARCHITECTURE D1, D6) and Zoekt MCP (D5) remain **target architecture**, not v0 deliverables. See [ARCHITECTURE.md](./ARCHITECTURE.md) § Current wedge.

## Related docs

- [CHARTER.md](./CHARTER.md) — success criteria and methodology
- [EVALUATION_CASES.md](./EVALUATION_CASES.md) — suite instrument (P1)
- [FAILURE_ANALYSIS.md](./FAILURE_ANALYSIS.md) — trap list
- [MCP_TOOL_CONTRACT.md](./MCP_TOOL_CONTRACT.md) — v0 `path` / `callers` / `callees` I/O
