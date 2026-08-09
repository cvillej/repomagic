# Charter: High-Fidelity Program Graph for Path Tracing

## 1. Problem

Build a local, multi-language program understanding system that, given real repositories, produces a queryable **Program Graph** accurate enough that an agent or human can reliably answer:

> From a concrete entry point (HTTP handler, CLI, job, message consumer, public API, test, …), what code, data accesses, configuration reads, and external interactions are reachable — with enough fidelity to be useful for understanding, debugging, security review, and change impact.

The system must work on repositories that are incomplete, multi-language, framework-heavy, and not necessarily buildable in the analysis environment. It must not require a full language toolchain or running language servers for every language as a hard dependency.

Primary architecture shape:

- Zoekt for fast text/symbol search
- Tree-sitter for multi-language ASTs
- Iterative graph construction (multi-pass resolution)
- Persistent graph store
- MCP server exposing high-level, agent-friendly tools

## Current H1 focus (wedge)

The **long-term charter** above applies to the full system. **What we build now** is narrower — see [MVP.md](./MVP.md):

- **Dual-store build** (pitch **P5**, shipped): Alembic migrations, models, writer libraries, dual-store ingest orchestration, Neo4j-backed structure MCP, and live inventory/Zoekt MCP handlers against local stores.
- **Dual-store product proof** (pitch **P6**, shipped): operator ingest CLI + R2/control path proof through Neo4j — see [INGEST_CLI.md](./INGEST_CLI.md).
- **Go R3 path fidelity** (pitch **P7**, shipped): chi-sqlx Create path proof in-memory + Neo4j — see [R3_PATH_FIDELITY.md](./R3_PATH_FIDELITY.md).
- **Docs + Shape Up hygiene** (pitch **P8**, shipped): R3/ENTRY_SINK/EVAL alignment, durable `test_seed_and_status`, Stub\* unexported from public stages.
- **Remaining HTTP→DB paths** (pitch **P9**, proofs shipped): R2 delete + R3 Get in-memory + Neo4j — see [P9_PATH_FIDELITY.md](./P9_PATH_FIDELITY.md).
- **Go path tracer foundation** (P3, shipped): parse → extract → import-aware resolve → structure MCP with confidence; eval suite R1–R3 ready-for-scoring.
- **FastAPI framework pack** (P4, shipped): R1 login/create paths on fixture slices.
- **Shipped (P11):** eval harness — `uv run repomagic-eval` ([P11_EVAL_HARNESS.md](./P11_EVAL_HARNESS.md))
- **Shipped (P15):** dev improve loop — Cursor harness roles + HITL ([DEV_HARNESS_LOOP.md](./DEV_HARNESS_LOOP.md))
- **Shipped (P13):** inventory MCP extensions — `list_imports`, `list_index_runs` ([P13_INVENTORY_GRAPH_EXTENSIONS.md](./P13_INVENTORY_GRAPH_EXTENSIONS.md))
- **Java R4 path fidelity** (pitch **P18**, shipped): Spring create/login path proof in-memory + Neo4j — see [P18_PATH_FIDELITY.md](./P18_PATH_FIDELITY.md).
- **Shipped (P19):** TS/JS pack + R5/R6 path proofs — [P19_PATH_FIDELITY.md](./P19_PATH_FIDELITY.md)
- **Shipped (P16):** incremental Zoekt (cheap reindex + skip-if-unchanged) — [P16_INCREMENTAL_ZOEKT.md](./P16_INCREMENTAL_ZOEKT.md)
- **Shipped (P17):** cross-repo Zoekt search (`repos=` + `SearchHit.repo`) — [P17_ZOEKT_CROSS_REPO.md](./P17_ZOEKT_CROSS_REPO.md)
- **Shipped (Shape Up):** commit-aware Zoekt (**P20**) → [P20_ZOEKT_COMMIT_AWARE.md](./P20_ZOEKT_COMMIT_AWARE.md). Post-P20 conveyor (**P21→P22→P23**) seeded on `cycle-9-post-p20-backlog`. Zoekt operator hardening (**P12**) → [P12_ZOEKT_HARDENING.md](./P12_ZOEKT_HARDENING.md). Evidence: [DELIVERY_AND_GAPS.md](./DELIVERY_AND_GAPS.md).
- **Config-sink pack (P10, shipped):** R1 Settings + R2 config→DB open — see [P10_PATH_FIDELITY.md](./P10_PATH_FIDELITY.md).

Project plan and bets live in the Shape Up database (`uv run repomagic-shapeup next`), not in markdown roadmaps.

## 2. Non-Goals (initial versions)

- Perfect soundness on highly dynamic code
- Full inter-procedural data-flow for every value
- Replacing production SAST tools or IDE language servers
- Equal support for every language on day one
- Real-time per-keystroke analysis

## 3. Success Criteria

Success is judged by **trustworthy, useful path answers**, not by edge count or language count.

### Path fidelity (primary)

- High-confidence paths from entry points to important sinks (DB, config, external calls) recover true structure with low rates of clearly wrong edges.
- An agent using only the MCP tools can reconstruct coherent stacks that a senior engineer recognizes as substantially correct.
- Seriously misleading answers (missing real critical paths, or inventing false ones with high confidence) are rare on the evaluation suite.

### Operability

- Produces a usable graph on medium multi-language repos without requiring them to build.
- Supports incremental update on ordinary file changes.
- Runs fully locally.
- Common path/callers/impact queries are fast enough for interactive agent use.

### Hybrid utility

- Zoekt-quality search remains first-class.
- Search and graph can be combined.
- MCP tools return structured, citable results (file, line range, confidence).

### Honesty & extensibility

- Edges carry resolution method and confidence.
- The system surfaces what it does not know.
- Adding a language or framework pattern is a bounded task.

### Evaluation discipline

- A versioned evaluation suite (repos + labeled entry points + expected sinks/paths) is the ground truth.
- Progress is measured against that suite.

### Definition of “better than prior systems”

On realistic multi-language codebases, the system produces path and impact answers that a senior engineer trusts as a primary exploration tool — without compilation, without collapsing under common framework patterns, and without flooding answers with low-confidence noise — while remaining local and agent-accessible via MCP.

## 4. Methodology

### Fail-fast

- Prefer small, testable increments.
- Every major design choice must be validated quickly against real code.
- Approaches that cannot show measurable improvement on the suite (or a focused micro-benchmark) in a short cycle are abandoned or radically simplified.
- Failed approaches and the reason for failure are recorded.

### Iterative improvement loop

```
run against real code
  → observe concrete failures/gaps
  → pick one high-leverage portion
  → improve it
  → re-run and measure
  → keep, revert, or narrow
  → loop
```

The system must be usable at every stage. Early versions may only have high-confidence simple calls; later versions add resolution power, entry-point modeling, data-access and config edges, etc. Each kept version must be strictly more useful than the previous on the success criteria.

### Observability of weakness

Unresolved calls, low-confidence edges, and missing definitions must be visible so the next iteration target is obvious.

## 5. Progress Measurement

Every meaningful change is measured at two levels.

### Local (this portion)

- What changed
- Which observed failure it targeted
- Before → after on the relevant micro-benchmark or suite slice
- Whether the intended metric moved correctly
- Whether new local failure modes appeared

### Global (tool as a whole)

- Effect on full evaluation suite (path recovery, misleading paths, answer usability)
- Effect on operability (index/incremental cost, query latency)
- Effect on agent usefulness (previously failing question classes)
- Net direction: more trustworthy and useful overall, or local win with global regression

### Required record for each iteration

```
Change:          <what>
Target failure:  <which gap>
Local result:    <metric(s) before → after>
Global result:   <suite / whole-tool effect>
Decision:        keep / revert / narrow / expand
Next pressure:   <what the run made obvious>
```

No significant change is accepted into the main line without a recorded local + global judgment.  
If we cannot tell whether a change helped the part *and* the whole, the change is not done.

### Early metrics (sufficient to start)

- Path recovery on labeled entry→sink examples (hit / miss / partial)
- Rate of clearly wrong high-confidence edges
- Important unresolved call sites
- Latency on a standard MCP question set
- Disciplined “would a senior engineer trust this answer?” on a fixed prompt set

Metrics may later become more formal; they must never be gameable by simply emitting more edges.

## 6. Working Rule

We do not optimize for a beautiful final architecture on paper.  
We optimize for a system that, at every iteration, produces better answers on real code and makes the next failure mode obvious.

## 7. Ethos: Pivot Without Fear

We are not attached to any particular library, intermediate representation, resolution strategy, graph store, or tool surface.

If evidence from the evaluation suite shows a major approach is a dead end, we pivot — including replacing core components — rather than protecting sunk cost.

### Architectural consequence

The system must be designed so that major pieces are replaceable:

- Clear boundaries between ingestion, parsing/AST extraction, symbol & call extraction, resolution passes, graph storage, and MCP/query layer
- Stable, minimal interfaces between those stages
- No deep entanglement of a specific library’s types or assumptions throughout the codebase
- Ability to run alternative implementations of a stage side-by-side or swap them with limited blast radius

The architecture exists to support aggressive experimentation and replacement, not to enshrine the first working version.

### Working rule

A clean, well-bounded design that lets us throw away a major piece is more valuable than a tightly integrated design that makes pivoting expensive.

We optimize for the ability to change our minds when the data demands it.
