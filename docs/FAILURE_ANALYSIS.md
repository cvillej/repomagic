# Failure Analysis: Existing Approaches vs Our Success Criteria

## Purpose

Record where prior systems and approaches fail against **our** problem and success criteria (see CHARTER.md). This is not a product review. It is a trap list: failure modes we must not repeat, and implications for architecture and the evaluation suite.

Judgment standard: can this approach reliably support

> entry point → reachable code → DB / config / external sinks

on incomplete, multi-language, framework-heavy repos, locally, with answers a senior engineer would trust?

---

## 1. Zoekt / search-only (+ weak navigation)

**What it optimizes for**  
Extremely fast exact and regex search over large multi-repo corpora. Mature trigram indexing. Excellent as a *search* engine.

**Where it breaks for path tracing**

- No real call graph. “Navigation” is search heuristics (name matching, ctags-style symbols), not resolved calls.
- Cannot answer “what does this handler reach?” without the user or agent manually chaining searches.
- Framework indirection (routers, DI, middleware) is invisible.
- DB queries and config reads appear only if you already know what strings to search for.
- High recall of text matches; near-zero structural path fidelity.

**Implication**  
Keep Zoekt as the search layer. Do not treat search hits as a substitute for a program graph. Evaluation cases must require multi-hop structure that pure search cannot honestly claim.

---

## 2. Sourcebot-style systems (Zoekt + heuristic nav + AI “ask”)

**What it optimizes for**  
Usable multi-repo search UI, basic go-to-definition / find-references via search heuristics, natural-language Q&A that drives search + nav tools.

**Where it breaks for path tracing**

- Code navigation remains search-based estimation, not precise resolution.
- “Ask” quality depends on the model repeatedly searching and stitching; it does not rest on a durable, queryable path graph.
- Cross-file and framework-mediated edges are fragile.
- No first-class model of entry points, data accesses, or config reads as graph entities.
- Answers can look coherent while missing critical sinks or inventing plausible-but-wrong chains.

**Implication**  
MCP tools that only wrap search + heuristic nav will fail our path-fidelity bar. The graph must be a real artifact, not a conversation-time reconstruction. Suite cases should include questions where heuristic nav systematically under- or over-connects.

---

## 3. Pure tree-sitter name matching

**What it optimizes for**  
Fast, multi-language AST extraction without compilation. Easy to run on arbitrary checkouts.

**Where it breaks for path tracing**

- Same-name functions across modules create false edges.
- Imports, aliases, re-exports, and qualified calls are under-resolved.
- Methods, interfaces, and dynamic dispatch are weakly handled.
- No distinction between “possible” and “definite” edges → noisy graphs.
- Framework magic (decorators, route tables, ORM helpers) often does not look like a normal call in the AST.
- Scales poorly in trust: more edges ≠ better paths.

**Implication**  
Tree-sitter is the right *parsing* foundation, not a complete resolution strategy. Multi-pass resolution, confidence, and explicit unresolved markers are mandatory. Evaluation must penalize high-confidence wrong edges, not reward edge volume.

---

## 4. OpenGrok / ctags + Lucene-style code search

**What it optimizes for**  
Classic symbol index + full-text search + cross-reference UX. Long history on large codebases.

**Where it breaks for path tracing**

- Symbols and text, not interprocedural paths.
- Ctags quality varies sharply by language and style.
- No native “from this entry, what is reachable?” query model.
- Weak on modern frameworks and multi-language boundaries.
- Incremental and agent-oriented workflows are secondary.

**Implication**  
Symbol indexes are useful inputs to resolution, not the graph itself. Do not confuse xref hyperlinks with path tracing.

---

## 5. Joern / Code Property Graph (CPG) style

**What it optimizes for**  
Deep static analysis: call graphs, control flow, data flow, taint-style queries. Strong when the representation builds successfully.

**Where it breaks for our constraints**

- Best results often assume more complete projects and language frontends that behave; incomplete or odd layouts degrade.
- Operational weight (setup, language coverage, build of the CPG) conflicts with “any GitHub repo, local, no full toolchain.”
- Query power is high; out-of-the-box agent-facing path answers are not the product shape.
- Multi-language monorepos remain uneven.
- Easy to over-invest in analysis depth that never gets exercised on the repos we actually care about.

**Implication**  
Borrow ideas (explicit graphs, data-flow later, queryability). Do not adopt a “must build a full CPG first” dependency for v1. Fail-fast: if a deep analysis path cannot prove value on the suite quickly, pivot.

---

## 6. CodeQL-style semantic analysis

**What it optimizes for**  
High-quality, query-driven semantic analysis (especially security). Excellent data-flow when databases build cleanly.

**Where it breaks for our constraints**

- Compiled languages and many real projects need a successful build / extraction step.
- Incomplete checkouts and messy monorepos are hostile.
- QL expertise is a steep cost for iterative product development.
- Not designed as a local, always-on agent graph for arbitrary repos.
- Latency and operational model differ from interactive MCP path tools.

**Implication**  
Treat CodeQL as a reference for what “good path/data-flow answers” can look like on supported projects—not as the runtime engine for our default pipeline.

---

## 7. SCIP / LSIF precise navigation indexes

**What it optimizes for**  
Precise definitions and references for IDE/code-host navigation when indexers run successfully.

**Where it breaks for path tracing**

- Index generation often depends on language tooling and project setup.
- Provides nav edges, not a rich model of entry points, sinks, or path queries.
- Multi-language and partial repos are inconsistent.
- Does not by itself answer “reachable DB/config from this handler.”

**Implication**  
Precise nav data is a valuable *signal* for resolution when available. It is optional enrichment, not a hard dependency, and not sufficient alone.

---

## 8. Recent agent-oriented code graphs  
(e.g. tracedecay-style, open-codebase-index-style, various tree-sitter + MCP graphs)

**What they optimize for**  
Local-first graphs, MCP tools (`callers`, `callees`, `impact`), faster agent loops, practical multi-language extraction.

**Where they still break for our bar**

- Resolution quality varies; many still lean on name-level or light heuristics under the hood.
- Entry-point and sink modeling (HTTP → service → DB/config) is often shallow or convention-specific.
- Confidence and “what we don’t know” are unevenly exposed.
- Path answers can be useful for navigation yet still miss framework-mediated or data-access edges.
- Easy to ship many MCP tools without proving path fidelity on hard cases.
- Risk of optimizing for demo queries instead of adversarial evaluation.

**Implication**  
Closest peers, not finished solutions. Adopt the agent/MCP orientation and local-first bias. Demand higher standards on resolution honesty, entry/sink modeling, and suite-driven proof. Do not assume “has callers/callees tools” equals our success criteria.

---

## Cross-cutting failure modes (trap list)

These recur across systems. Our design and evaluation must confront them explicitly.

| Failure mode | Description | Design / suite pressure |
|--------------|-------------|-------------------------|
| **Search ≠ path** | Text matches treated as structural truth | Suite cases requiring multi-hop reachability |
| **Name collision edges** | Same symbol name → false calls | Confidence + resolution method on edges; penalize misleading |
| **Framework blindness** | Routers, DI, middleware, ORM invisible | Explicit entry/sink modeling; framework-tagged cases |
| **Build requirement** | Analysis needs full compile/extract | Non-negotiable: works on incomplete checkouts |
| **Edge inflation** | More edges look like progress | Score trust and misleading rate, not edge count |
| **Conversation-only graph** | Paths exist only inside an LLM trace | Durable graph artifact + deterministic tools |
| **Silent unknowns** | Unresolved calls hidden | Surface unresolved / low-confidence as first-class |
| **Single-language depth** | Great on one language, weak elsewhere | Multi-language cases in suite; bounded per-language work |
| **No incremental story** | Full rebuild only | Operability criterion; later suite checks |
| **Agent tool sprawl** | Many tools, weak core fidelity | Prefer fewer tools that answer path questions well |

---

## What “good” must include (derived requirements)

From the failures above, any approach that meets our charter must:

1. **Separate search from graph** — Zoekt (or equivalent) for text; graph for structure.
2. **Use ASTs (tree-sitter) as input, not as the answer** — extraction then multi-pass resolution.
3. **Carry confidence and resolution method on edges** — enable honest answers and debugging of the analyzer.
4. **Model entry points and sinks explicitly** — not only generic functions.
5. **Work without a full build** — incomplete repos are normal.
6. **Persist a queryable graph** — not only ephemeral agent reasoning.
7. **Make weaknesses visible** — unresolved and low-confidence edges drive the iteration loop.
8. **Prove progress on a suite that punishes misleading paths** — not on demo cherry-picks.

---

## Implications for the evaluation suite

The suite must include cases that expose:

- Cross-file resolution (not only same-file)
- Name collisions / overloaded names
- HTTP (or similar) entry points through framework indirection
- At least one real DB or config sink on a path
- Situations where pure search would “find strings” but not the true path
- At least one case where naive name matching produces a tempting wrong edge

If the suite only contains easy same-file chains, we will not detect the failures above.

---

## Implications for architecture (preview)

Aligned with CHARTER pivot ethos:

- Stages with replaceable boundaries: ingest → parse/extract → resolve → store → query/MCP
- Resolution as iterative passes, not one-shot name match
- Graph schema that can represent calls, entries, sinks, and confidence before we add full data-flow
- Hybrid queries: search constrained by or combined with graph reachability

Detailed IR and stage design: [STAGE_IR.md](./STAGE_IR.md). They must be shaped by this failure list.

---

## Working rule

When proposing a design or dependency, ask:

> Which failure mode on this list does it still inherit, and how will the evaluation suite catch that?

If the answer is unclear, the proposal is not ready.
