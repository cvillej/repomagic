# Initial Evaluation Suite

## Purpose

The evaluation suite is the primary instrument for measuring progress.  
Every meaningful change is judged by whether it improves results on this suite (local slice and/or whole suite) without unacceptable global regression.

The suite exists to answer:

- Are we recovering the paths that matter?
- Are we introducing misleading high-confidence answers?
- Is the tool becoming more useful to an agent on realistic questions?

It is versioned and evolves, but changes to the suite itself are deliberate and recorded.

## Design Principles

- **Small and serious** over large and vague.
- Real repositories preferred over synthetic micro-examples (synthetic cases may supplement, not replace).
- Labeled entry points and expected outcomes must be specific enough to score.
- Scoring must resist being gamed by emitting more edges or lower-confidence noise.
- Early suite prioritizes clarity of judgment over statistical perfection.

## Suite Contents

### 1. Repositories

A small set of repositories chosen for:

- Realistic structure (not toy demos)
- Presence of clear entry points (HTTP handlers, CLIs, jobs, etc.)
- Reachable interesting sinks (database access, config reads, external calls)
- Mix of straightforward and framework-influenced control flow
- Ability to run analysis without a full production build

Each repo entry records:

- Identity (name, source, revision/commit)
- Languages present
- Why it was included
- Any setup notes required for analysis (e.g., partial checkout expectations)

### 2. Cases

A **case** is the unit of evaluation:

| Field | Description |
|-------|-------------|
| `id` | Stable identifier |
| `repo` | Repository reference |
| `entry_point` | Concrete starting point (file + symbol or route/handler identity) |
| `question` | Natural-language form of what we want answered (agent-facing) |
| `expected` | Key intermediate functions, sinks, or path properties that should appear |
| `must_not` | Critical false claims that must not appear with high confidence |
| `notes` | Framework quirks, known ambiguity, acceptable partial answers |
| `tags` | e.g. `http`, `db`, `config`, `cross-file`, `framework` |

Expected outcomes focus on **important** nodes and relationships, not exhaustive enumeration of every incidental call.

### 3. Scoring

For each case, after a run, record:

**Path recovery**

- `hit` — expected key elements substantially present
- `partial` — some important elements present, clear gaps remain
- `miss` — fails to recover the important structure

**Misleading risk**

- `clean` — no serious false high-confidence claims
- `noisy` — distracting low-value or uncertain material, but not critically wrong
- `misleading` — high-confidence wrong path or critical omission presented as solid

**Trust judgment** (disciplined, not casual)

- Would a senior engineer treat this answer as a usable primary exploration result? (`yes` / `partial` / `no`)

**Optional quantitative notes**

- Unresolved important call sites
- Latency for the MCP-style question
- Confidence distribution of edges on the recovered path

Aggregate suite scores are tracked over time (e.g., counts of hit/partial/miss, misleading rate, trust rate). The goal is directional improvement, not a single composite vanity metric.

## Process Rules

1. **Version the suite.** Any addition, removal, or relabeling of cases is recorded with reason.
2. **Do not tune only to the suite.** If the system overfits labels while remaining weak on nearby real questions, expand or adjust cases.
3. **Every significant change cites suite effect.** Local micro-benchmarks are allowed; global suite judgment is still required before accepting a change.
4. **Failures are first-class data.** Misses and misleading results become the backlog of next iteration targets.
5. **Keep the suite runnable.** If a case becomes too costly or environment-dependent to run, fix the case definition or replace it; do not let the suite rot.

## Initial Scope (first version)

Aim for a minimal viable suite:

- A handful of repositories (on the order of 3–8)
- On the order of 10–30 labeled cases
- Coverage across at least: same-file paths, cross-file paths, HTTP-style entry points, and one or more sink types (DB and/or config)
- Enough framework realism to expose naive name-matching failures

Expand only when the current suite no longer discriminates usefully between better and worse systems.

## Outputs of an Evaluation Run

Each run produces:

- Per-case scores (`hit` / `partial` / `miss`, misleading risk, trust)
- Suite-level summary (counts and notable regressions/improvements)
- List of highest-priority failure modes observed
- Linkage to the change under test (or baseline)

These outputs feed the iteration record required by the charter:

```
Change / Baseline
Target failure
Local result
Global (suite) result
Decision
Next pressure
```

## Non-Goals of the Initial Suite

- Comprehensive language coverage
- Statistical significance across hundreds of repos
- Perfect ground-truth call graphs for entire programs
- Automated scoring of every possible edge

The initial suite only needs to make progress and regression **obvious**.

## Case Template

Use this template when adding cases:

```yaml
id: <stable-id>
repo: <name-or-url>@<revision>
entry_point:
  kind: http_handler | cli | job | function | other
  location: <file:line or symbol>
  identity: <route name / function name / etc.>
question: |
  <agent-facing natural language question>
expected:
  - <key intermediate or sink>
  - <...>
must_not:
  - <critical false claim>
notes: |
  <framework quirks, ambiguity, acceptable partials>
tags:
  - http
  - db
  - cross-file
```

## Iteration Record Template

```text
Change:          <what>
Target failure:  <which gap>
Local result:    <metric(s) before → after>
Global result:   <suite / whole-tool effect>
Decision:        keep / revert / narrow / expand
Next pressure:   <what the run made obvious>
```
