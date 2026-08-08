# Evaluation Cases — Concrete First Repos and Case Candidates

## Purpose

Fill the evaluation suite design (`EVALUATION_SUITE.md`) with concrete repositories and case candidates shaped by the failure pressures in `FAILURE_ANALYSIS.md`.

This document is the **instrument**, not yet a scored run. Case details (exact symbols, file paths) are refined when a revision is pinned and a baseline is run. Until then, cases state the *intent* and the *failure mode they must expose*.

---

## How to complete this suite (instructions for later)

Work through these steps in order. Do not mark the suite ready for scored runs until the checklist at the end is satisfied.

### Step 1 — Confirm or replace candidate repos

For each R1–R5 (and any you add):

1. Clone or browse the repo; confirm it still matches selection criteria.
2. Drop or replace any repo that is abandoned, huge beyond hand-labeling, or lacks a clear HTTP→DB path.
3. For R4/R5, **choose one concrete repository URL** (not a family of options).
4. Update the repo table: identity, languages, why included, failure pressures, analysis notes.

### Step 2 — Pin revisions

1. Choose a **commit SHA** (preferred) or immutable tag for each accepted repo.
2. Record it in the repo table under **Revision**.
3. Optionally note date and short reason (“stable release”, “known good path layout”).
4. Any later pin change = suite version bump + note in changelog (see Step 7).

### Step 3 — Hand-walk and label each case

For each case ID:

1. Open the pinned tree; find the real **entry point** (file path, function/method or route registration, approximate line).
2. Manually trace the important path to sinks (DB, config, external). Write down:
   - Key intermediate functions/types (qualified names if possible)
   - Sink sites (e.g. `session.execute`, `db.Query`, `repo.Save`)
3. Fill:
   - `entry_point.location` — `path/to/file.ext` + symbol and/or line range
   - `entry_point.identity` — stable human name (route + method, handler name)
   - `expected` — bullet list of **important** nodes/edges only (not every incidental call)
   - `must_not` — false claims that would mislead a senior engineer if asserted with high confidence
   - `notes` — framework quirks, acceptable partials, ambiguity
4. Confirm `tags` are accurate (see tagging rules below).
5. If the path cannot be understood by hand in reasonable time, simplify the case or replace the repo.

### Step 4 — Tagging rules

Every case must have tags from this controlled set (add new tags only when needed and document them here):

| Tag | Meaning |
|-----|---------|
| `http` | Entry is an HTTP handler/route |
| `cli` | Entry is a CLI command |
| `job` | Entry is a job/worker/consumer |
| `db` | Path should reach database/ORM/store access |
| `config` | Path should reach configuration read |
| `external` | Path should reach external HTTP/message/IO sink |
| `cross-file` | Path spans more than one file |
| `cross-package` | Path spans packages/modules |
| `framework` | Framework routing, middleware, or DI is material |
| `name-collision` | Correctness requires not linking same-named wrong callees |
| `same-file` | Control case confined to one file |
| `search-insufficient` | Correct answer needs structure, not text search alone |

**Rules**

- Prefer fewer accurate tags over many vague ones.
- `search-insufficient` should be true for almost all multi-hop path cases.
- Coverage matrix at the bottom must stay consistent with case tags when you edit tags.

### Step 5 — Name-collision and control cases

1. Implement `r5-name-collision-guard` (or equivalent) with **two real same-named symbols** in the pinned tree; document which is correct.
2. Ensure `ctrl-same-file-chain` exists (tiny fixture or trivial path in an existing repo) so extraction breakage is obvious.

### Step 6 — Baseline expectations (optional but recommended)

Before any analyzer exists, optionally record a **human baseline** per case:

- One-paragraph “gold path” narrative
- List of files that must appear
- Whether a pure-Zoekt/search agent would likely fail

Store under each case as `human_baseline:` or in a sibling notes file. This makes later scoring faster.

### Step 7 — Version and readiness

When Steps 1–5 are done for the initial batch:

1. Set `suite_version` (e.g. `0.2.0`).
2. Set `status: ready-for-scoring` (or keep `candidates` if anything is still TBD).
3. Add a short changelog entry:

```text
## Changelog
### 0.2.0 — YYYY-MM-DD
- Pinned R1–R5 to SHAs …
- Hand-labeled cases … 
- Added name-collision pair in …
```

4. Only then use cases for charter iteration records and scored runs.

### Checklist (copy when working)

```text
[ ] R1–R5 confirmed or replaced with single concrete URLs
[ ] Each accepted repo has commit SHA pin
[ ] Each case has entry_point.location + identity filled
[ ] Each case has expected[] and must_not[] filled from hand walk
[ ] Tags valid and coverage matrix updated
[ ] Name-collision case has concrete correct vs incorrect symbols
[ ] Same-file control case present
[ ] suite_version bumped; status reflects readiness
[ ] Changelog note written
```

### What “done enough for v1 scoring” means

- At least **3 repos** pinned
- At least **8 cases** fully labeled (entry + expected + must_not + tags)
- Coverage includes: cross-file, http+db, config, framework, and either name-collision or a documented deferral
- Control same-file case present

You can expand beyond that later; do not block scoring on perfection.

---

## Selection criteria

Repos are chosen when they:

- Are real application code (not toy one-file demos)
- Have clear HTTP (or similar) entry points
- Have reachable data-access and/or config sinks across files
- Can be analyzed without a successful full production build
- Stress at least one trap from the failure analysis (framework indirection, cross-file resolution, layered architecture, name ambiguity, etc.)
- Are small enough to reason about by hand when labeling

## Pinning policy

- Each accepted repo is pinned to a **git revision** (commit SHA or tag) before it counts for scored runs.
- Changing a pin is a suite version change and must be recorded with reason.
- Until pinned, treat cases as **candidates**.

## Candidate repositories

### R1 — FastAPI Full Stack Template (backend)

| Field | Value |
|-------|--------|
| **Identity** | [fastapi/full-stack-fastapi-template](https://github.com/fastapi/full-stack-fastapi-template) (backend under `backend/`) |
| **Languages** | Python |
| **Why included** | Production-shaped FastAPI app: routes → services/CRUD → SQLModel/DB; settings/config; multi-file layout. Exercises framework routing and ORM sinks. |
| **Failure pressures** | Framework entry points, cross-file calls, DB sinks, config reads |
| **Analysis notes** | Prefer analyzing `backend/` tree; frontend optional for v1 suite |
| **Revision** | *TBD — pin before scored runs* |

### R2 — Go todo API microservice example

| Field | Value |
|-------|--------|
| **Identity** | [MarioCarrion/todo-api-microservice-example](https://github.com/MarioCarrion/todo-api-microservice-example) |
| **Languages** | Go |
| **Why included** | Explicit layered design: HTTP handler → service → repository/DB; config via env; clear package boundaries. Good for cross-package resolution without Python/JS framework magic. |
| **Failure pressures** | Cross-file/package calls, entry→DB path, config loading |
| **Revision** | *TBD* |

### R3 — go8 starter (Chi + sqlx/ent)

| Field | Value |
|-------|--------|
| **Identity** | [gmhafiz/go8](https://github.com/gmhafiz/go8) |
| **Languages** | Go |
| **Why included** | Handler → domain → store layering; env-based config; realistic API kit structure. Complements R2 with different router/store patterns. |
| **Failure pressures** | Cross-package resolution, HTTP entry, DB store sinks, config |
| **Revision** | *TBD* |

### R4 — RealWorld backend (pick one implementation)

| Field | Value |
|-------|--------|
| **Identity** | One RealWorld-compliant backend, e.g. [gothinkster/laravel-realworld-example-app](https://github.com/gothinkster/laravel-realworld-example-app) or a maintained Python/Go/Node RealWorld backend from [CodebaseShow / RealWorld](https://github.com/gothinkster/realworld) |
| **Languages** | Depends on implementation (start with one) |
| **Why included** | Same domain (articles, auth, comments) with real HTTP surface and persistence; framework-heavy enough to break naive name matching; widely understood. |
| **Failure pressures** | Framework indirection, multi-module paths, auth middleware, DB sinks |
| **Revision** | *TBD* — choose implementation + pin |

### R5 — Express layered API (repository pattern)

| Field | Value |
|-------|--------|
| **Identity** | A small Express + TypeScript/JavaScript app with routes → controller/service → repository (candidate: clean-architecture Express examples such as repository-pattern demos; finalize one maintained repo at pin time) |
| **Languages** | JavaScript / TypeScript |
| **Why included** | Dynamic language + common Node layering; DI or manual injection; config modules. Stresses resolution under weaker static types. |
| **Failure pressures** | Name collisions, dynamic requires/imports, cross-file paths, DB sinks |
| **Revision** | *TBD* |

### Optional later

- A second RealWorld implementation in a different language (cross-language suite expansion)
- A deliberately small same-file-only micro fixture (positive control for basic extraction)
- A case engineered for **name collision** (two `process` / `handle` / `save` functions in different modules)

---

## Initial case candidates

Cases use stable IDs. `entry_point` and `expected` are refined after pin + manual path walk.

### Coverage goals for v1

| Pressure | At least one case |
|----------|-------------------|
| Same-file simple chain | yes |
| Cross-file / cross-package | yes |
| HTTP entry → service → DB | yes |
| Config read on path | yes |
| Framework routing / middleware | yes |
| Tempting wrong edge (name collision or overload) | yes (as soon as labeled) |
| Pure search insufficient | yes (path requires structure, not string grep alone) |

---

### Cases for R1 (FastAPI full-stack backend)

```yaml
id: r1-http-login-db
repo: fastapi/full-stack-fastapi-template (backend)
entry_point:
  kind: http_handler
  identity: login / access-token endpoint (refine after pin)
question: |
  From the login (or token) HTTP handler, what code runs and what database
  or user-store operations and settings/config reads are on the path?
expected:
  - route/handler function
  - auth or CRUD/service layer involved in credential check
  - DB/session or user lookup sink
  - settings/config usage if present on path
must_not:
  - claim the handler never touches user persistence if it does
  - high-confidence path through unrelated item CRUD only
tags: [http, db, config, cross-file, framework]
notes: |
  Framework routing (FastAPI dependencies/security) is the hard part.
  Score partial if core chain is present but dependency injection edges are missing.
```

```yaml
id: r1-http-create-item-db
repo: fastapi/full-stack-fastapi-template (backend)
entry_point:
  kind: http_handler
  identity: create item endpoint
question: |
  From the create-item HTTP handler, trace to persistence: which functions
  run and what DB write/read operations occur?
expected:
  - handler
  - crud/service create path
  - model/DB interaction
must_not:
  - high-confidence path that skips persistence when create always stores
tags: [http, db, cross-file, framework]
```

```yaml
id: r1-config-settings
repo: fastapi/full-stack-fastapi-template (backend)
entry_point:
  kind: function
  identity: settings/config load or first consumer in app startup/API
question: |
  Where is application configuration defined and which request paths
  or services read it?
expected:
  - settings module / Settings class
  - at least one realistic consumer on an API path
tags: [config, cross-file]
notes: |
  May be scored more loosely early; still important for sink modeling.
```

---

### Cases for R2 (Go todo API)

```yaml
id: r2-http-create-task-db
repo: MarioCarrion/todo-api-microservice-example
entry_point:
  kind: http_handler
  identity: create task / POST task handler
question: |
  From the HTTP handler that creates a task, what service and repository
  functions run, and where does the database write happen?
expected:
  - REST/handler Register path
  - service layer method
  - repository/postgresql store method
  - DB exec/query sink
must_not:
  - high-confidence edge from handler directly to unrelated packages only
tags: [http, db, cross-file]
notes: |
  Layered Go should be resolvable with good import-aware resolution.
  Failure of pure name match if multiple New/Create symbols exist.
```

```yaml
id: r2-config-db-open
repo: MarioCarrion/todo-api-microservice-example
entry_point:
  kind: function
  identity: main / server wiring that opens DB from config
question: |
  How does configuration flow into database connection setup at startup?
expected:
  - config/env read
  - DB open/connect construction
tags: [config, db, cross-file]
```

---

### Cases for R3 (go8)

```yaml
id: r3-http-resource-store
repo: gmhafiz/go8
entry_point:
  kind: http_handler
  identity: a primary resource create or get handler (refine after pin)
question: |
  From this HTTP handler, trace through domain/service to the store/DB layer.
expected:
  - handler
  - domain/service
  - store/repository DB access
tags: [http, db, cross-file]
```

---

### Cases for R4 (RealWorld backend)

```yaml
id: r4-http-create-article-db
repo: <pinned RealWorld backend>
entry_point:
  kind: http_handler
  identity: create article API endpoint
question: |
  From create-article, what service/domain and persistence code runs?
expected:
  - controller/handler
  - article service or interactor
  - repository/ORM write
must_not:
  - omit auth middleware if it always wraps the route and is required for fidelity
tags: [http, db, framework, cross-file]
notes: |
  Framework middleware and route registration are deliberate difficulty.
```

```yaml
id: r4-http-login-db
repo: <pinned RealWorld backend>
entry_point:
  kind: http_handler
  identity: login endpoint
question: |
  From login, what user lookup and credential check path reaches the database?
expected:
  - handler
  - auth/user service
  - user repository / DB read
tags: [http, db, framework, cross-file]
```

---

### Cases for R5 (Express layered)

```yaml
id: r5-http-create-resource-db
repo: <pinned Express layered API>
entry_point:
  kind: http_handler
  identity: POST create resource route handler
question: |
  From the route handler, trace service and repository to the DB call.
expected:
  - route handler
  - service
  - repository
  - DB query/execute
tags: [http, db, cross-file]
notes: |
  JS/TS resolution and possible default exports are the pressure test.
```

```yaml
id: r5-name-collision-guard
repo: <pinned Express layered API or synthetic supplement>
entry_point:
  kind: function
  identity: a handler that calls a locally correct `save` / `process` 
question: |
  Which `save` (or similarly common name) is actually called—not every
  same-named function in the repo?
expected:
  - correct callee only (or correct ranked high-confidence)
must_not:
  - high-confidence edges to unrelated same-named functions in other modules
tags: [cross-file, name-collision]
notes: |
  Critical anti-gaming case for name-matching graphs.
```

---

### Control case (optional micro fixture)

```yaml
id: ctrl-same-file-chain
repo: <tiny fixture repo or single package in suite>
entry_point:
  kind: function
  identity: entry() that calls mid() that calls sink_db()
question: |
  Report the call chain from entry to sink_db.
expected:
  - entry → mid → sink_db
must_not:
  - miss the only chain in a three-function file
tags: [same-file]
notes: |
  If this misses, extraction is broken; do not interpret other scores.
```

---

## Coverage matrix (v1 target)

| Case ID | http | db | config | cross-file | framework | name-collision | search-insufficient |
|---------|------|----|--------|------------|-----------|----------------|---------------------|
| r1-http-login-db | ✓ | ✓ | ✓ | ✓ | ✓ | | ✓ |
| r1-http-create-item-db | ✓ | ✓ | | ✓ | ✓ | | ✓ |
| r1-config-settings | | | ✓ | ✓ | | | |
| r2-http-create-task-db | ✓ | ✓ | | ✓ | | | ✓ |
| r2-config-db-open | | ✓ | ✓ | ✓ | | | |
| r3-http-resource-store | ✓ | ✓ | | ✓ | | | ✓ |
| r4-http-create-article-db | ✓ | ✓ | | ✓ | ✓ | | ✓ |
| r4-http-login-db | ✓ | ✓ | | ✓ | ✓ | | ✓ |
| r5-http-create-resource-db | ✓ | ✓ | | ✓ | | | ✓ |
| r5-name-collision-guard | | | | ✓ | | ✓ | ✓ |
| ctrl-same-file-chain | | ✓ | | | | | |

---

## Scoring reminder

Per `EVALUATION_SUITE.md`, each run records for every case:

- Path recovery: `hit` | `partial` | `miss`
- Misleading risk: `clean` | `noisy` | `misleading`
- Trust: `yes` | `partial` | `no`

Do not reward edge volume. A graph that links every `save` to every other `save` should score **misleading**, not hit.

---

## Next steps for this document

Follow **How to complete this suite (instructions for later)** at the top of this file.

Summary:

1. Confirm/replace repos → pin SHAs  
2. Hand-walk paths → fill `entry_point`, `expected`, `must_not`, `notes`  
3. Apply tagging rules; update coverage matrix  
4. Concrete name-collision + same-file control  
5. Bump `suite_version`, set status, write changelog  
6. Only then use for scored runs / charter iteration records  

## Suite version

```text
suite_version: 0.1.0-candidates
status: candidates — not yet pinned or hand-labeled for scoring
```

## Changelog

### 0.1.0-candidates

- Initial candidate repos R1–R5 and case intents
- Instructions for pinning, hand-labeling, tagging, versioning, and readiness checklist added

