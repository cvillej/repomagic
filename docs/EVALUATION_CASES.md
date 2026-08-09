# Evaluation Cases — Pinned Repos and Hand-Labeled Cases

## Purpose

Fill the evaluation suite design (`EVALUATION_SUITE.md`) with concrete repositories and cases shaped by the failure pressures in `FAILURE_ANALYSIS.md`.

This document is the **scoring instrument**. Agent runs use the fixed-prompt protocol in `EVALUATION_SUITE.md` § Agent-behavior evaluation protocol.

Local clones for labeling live under gitignored `.cache/eval-repos/` (not committed).

### Ready-for-scoring vs product-proven

These terms are **not** interchangeable:

| Term | Meaning |
|------|---------|
| **Ready-for-scoring** | Case is pinned + hand-labeled (`entry_point` / `expected` / `must_not`). Suitable for human/agent scoring against the suite rubric. Does **not** claim product MCP `path` proof. |
| **Product-proven** | Automated pytest proves hit+clean (or documented honest partial) on an in-tree fixture or slice via MCP/`query_path` (and where applicable Neo4j after ingest). The fixture may be suite-shaped rather than the pinned full repo. |

Suite status `ready-for-scoring` means the **scoring instrument** is complete for the labeled set. It does **not** mean every case is product-proven. See [Labeled vs product-proven](#labeled-vs-product-proven).

---

## How to complete this suite

Work through these steps when changing the suite. Do not mark ready-for-scoring until the checklist is satisfied.

### Checklist (0.2.0)

```text
[x] R1–R4 confirmed; R5/R6 deferred (candidates only)
[x] Each accepted repo (R1–R3) has commit SHA pin
[x] Each scored case has entry_point.location + identity filled
[x] Each scored case has expected[] and must_not[] filled from hand walk
[x] Tags valid and coverage matrix updated
[x] Name-collision: documented deferral (see below)
[x] Same-file control case present (eval/fixtures/same-file-chain)
[x] suite_version bumped; status reflects readiness
[x] Changelog note written
```

### What “done enough for v1 scoring” means

- At least **3 repos** pinned (R1–R3)
- At least **8 cases** fully labeled (entry + expected + must_not + tags)
- Coverage includes: cross-file, http+db, config, framework, and either name-collision or a documented deferral
- Control same-file case present

---

## Selection criteria

Repos are chosen when they:

- Are real application code (not toy one-file demos)
- Have clear HTTP (or similar) entry points
- Have reachable data-access and/or config sinks across files
- Can be analyzed without a successful full production build
- Stress at least one trap from the failure analysis
- Are small enough to reason about by hand when labeling

## Pinning policy

- Each accepted repo is pinned to a **git revision** (commit SHA or tag) before it counts for scored runs.
- Changing a pin is a suite version change and must be recorded with reason.
- Until pinned, treat cases as **candidates**.

---

## Name-collision (scheduled P19)

P1 deferred name-collision until R1–R3 shipped. **R5/R6 are now pinned** (suite 0.3.0); hand-labels and `r5-name-collision-guard` ship under pitch **P19** (TypeScript/JavaScript pack).

| Item | Decision |
|------|----------|
| `r5-name-collision-guard` | Scheduled P19; R5 pinned at TS tip |
| Synthetic Express collision | Not invented; use RealWorld Express layers |
| Natural collision in R2/R3 | R2 elasticsearch stub remains partial pressure only; dedicated case under P19 |

---

## Pinned repositories

### R1 — FastAPI Full Stack Template (backend)

| Field | Value |
|-------|--------|
| **Identity** | [fastapi/full-stack-fastapi-template](https://github.com/fastapi/full-stack-fastapi-template) (backend under `backend/`) |
| **Languages** | Python |
| **Why included** | Production-shaped FastAPI app: routes → CRUD/session → SQLModel/DB; settings/config; multi-file layout. |
| **Failure pressures** | Framework entry points, cross-file calls, DB sinks, config reads |
| **Analysis notes** | Prefer analyzing `backend/` tree; frontend optional for v1 suite |
| **Revision** | `d506ea4883c0f7bfcf5280921cfc407c46808711` (2026-08-07; default-branch HEAD at pin — release notes update; HTTP→DB paths intact) |

### R2 — Go todo API microservice example

| Field | Value |
|-------|--------|
| **Identity** | [MarioCarrion/todo-api-microservice-example](https://github.com/MarioCarrion/todo-api-microservice-example) |
| **Languages** | Go |
| **Why included** | Explicit layered design: HTTP handler → service → repository/DB; config via env; clear package boundaries. |
| **Failure pressures** | Cross-file/package calls, entry→DB path, config loading |
| **Revision** | `67d0742177b5dbc9ddfcddaf4769d814d8ba0d5d` (2026-08-06; default-branch HEAD at pin — tooling bump; layered task path intact) |

### R3 — go8 starter (Chi + sqlx/ent)

| Field | Value |
|-------|--------|
| **Identity** | [gmhafiz/go8](https://github.com/gmhafiz/go8) (module path `codeberg.org/gmhafiz/go8`) |
| **Languages** | Go |
| **Why included** | Handler → usecase → store layering; env-based config; realistic API kit structure. Complements R2 with Chi/sqlx patterns. |
| **Failure pressures** | Cross-package resolution, HTTP entry, DB store sinks, config |
| **Revision** | `e603f5572d62a3b53cbc7e3bb5bdd63a3dffa203` (2026-01-31; tip at pin — Codeberg module move; book HTTP→DB path intact) |

### R4 — Spring Boot RealWorld (Java)

| Field | Value |
|-------|--------|
| **Identity** | [raeperd/realworld-springboot-java](https://github.com/raeperd/realworld-springboot-java) |
| **Languages** | Java |
| **Why included** | RealWorld API; Spring RestController → domain Service → Repository; active maintenance; analyzable without full Gradle success for labeling |
| **Failure pressures** | Framework routing, cross-layer calls, JPA/repository DB sinks |
| **Revision** | `07e3d0c2229ce931b067a6f835e9b1419d096dcd` (2026-08-04; default-branch HEAD at pin) |

### R5 — Node Express RealWorld (TypeScript)

| Field | Value |
|-------|--------|
| **Identity** | [gothinkster/node-express-realworld-example-app](https://github.com/gothinkster/node-express-realworld-example-app) |
| **Languages** | TypeScript (Express + Prisma) |
| **Why included** | Canonical RealWorld Node stack; controller/service layers; name-collision pressure vs same-named services |
| **Failure pressures** | Dynamic dispatch, cross-file Express routes, ORM sinks, name collision |
| **Revision** | `30b68e1e881462b2f4164ea09ab4c4f5699c7b0b` (2024-01-04; TS/Prisma tip at pin) |

### R6 — Node Express RealWorld (classic JavaScript)

| Field | Value |
|-------|--------|
| **Identity** | Same repo as R5 — pre-TypeScript rewrite |
| **Languages** | JavaScript |
| **Why included** | Pure `.js` Express + Mongoose routes→models; JS analysis target separate from TS tip |
| **Failure pressures** | Dynamic language, callback/async patterns, route→model DB path |
| **Revision** | `2ee9337b777677b9bab841cad8172ff54ada373c` (2017-09-20; last classic Express+Mongoose tree before later rewrites) |

---

## Tagged vocabulary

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

---

## Coverage goals for v1

| Pressure | Status in 0.2.0 |
|----------|-----------------|
| Same-file simple chain | yes (`ctrl-same-file-chain`) |
| Cross-file / cross-package | yes |
| HTTP entry → service → DB | yes (R1–R3) |
| Config read on path | yes |
| Framework routing / middleware | yes (R1 FastAPI deps) |
| Tempting wrong edge (name collision) | **scheduled P19** (R5/R6 pinned) |
| Pure search insufficient | yes |

---

## Labeled cases (ready for scoring)

Hand-labeled ground truth for scored runs. Labels define what to score; they are **not** automated MCP product proof. Per-case product status is in [Labeled vs product-proven](#labeled-vs-product-proven).

### Cases for R1 (FastAPI full-stack backend)

```yaml
id: r1-http-login-db
repo: fastapi/full-stack-fastapi-template@d506ea4883c0f7bfcf5280921cfc407c46808711
entry_point:
  kind: http_handler
  location: backend/app/api/routes/login.py:24-42 (login_access_token)
  identity: POST /login/access-token → login_access_token
question: |
  From the login (access-token) HTTP handler, what code runs and what database
  or user-store operations and settings/config reads are on the path?
expected:
  - login_access_token (backend/app/api/routes/login.py)
  - crud.authenticate → crud.get_user_by_email (backend/app/crud.py)
  - session.exec / select(User) user lookup sink
  - settings.ACCESS_TOKEN_EXPIRE_MINUTES (app.core.config.settings)
  - security.create_access_token (backend/app/core/security.py)
must_not:
  - claim the handler never touches user persistence
  - high-confidence path that only goes through item CRUD (create_item / items routes)
  - high-confidence edge that skips authenticate when credential check always runs
tags: [http, db, config, cross-file, framework, search-insufficient]
notes: |
  SessionDep injects DB session via FastAPI Depends (app.api.deps.get_db).
  Score partial if core chain present but dependency-injection edges are missing.
```

```yaml
id: r1-http-create-item-db
repo: fastapi/full-stack-fastapi-template@d506ea4883c0f7bfcf5280921cfc407c46808711
entry_point:
  kind: http_handler
  location: backend/app/api/routes/items.py:62-72 (create_item)
  identity: POST /items/ → create_item
question: |
  From the create-item HTTP handler, trace to persistence: which functions
  run and what DB write/read operations occur?
expected:
  - create_item handler (backend/app/api/routes/items.py)
  - Item.model_validate with owner_id from current_user
  - session.add / session.commit / session.refresh persistence sinks
  - CurrentUser / get_current_user dependency (backend/app/api/deps.py) on path for auth
must_not:
  - high-confidence claim that create always goes through crud.create_item
    (handler inlines session.add/commit; crud.create_item exists but is unused here)
  - high-confidence path that skips persistence when create always stores
tags: [http, db, cross-file, framework, search-insufficient]
notes: |
  Important anti-gaming: crud.create_item is a same-named temptation; correct path
  does not call it from this handler.
```

```yaml
id: r1-config-settings
repo: fastapi/full-stack-fastapi-template@d506ea4883c0f7bfcf5280921cfc407c46808711
entry_point:
  kind: function
  location: backend/app/core/config.py:25-118 (Settings class; settings = Settings())
  identity: Settings / module-level settings load
question: |
  Where is application configuration defined and which request paths
  or services read it?
expected:
  - Settings (pydantic BaseSettings) in backend/app/core/config.py
  - module-level settings = Settings()
  - consumer: login_access_token reads settings.ACCESS_TOKEN_EXPIRE_MINUTES
  - consumer: engine uses settings.SQLALCHEMY_DATABASE_URI (backend/app/core/db.py)
must_not:
  - claim settings are unused by API paths
tags: [config, cross-file, db]
notes: |
  Acceptable partial if Settings definition + at least one of login or db.py consumer is recovered.
```

---

### Cases for R2 (Go todo API)

```yaml
id: r2-http-create-task-db
repo: MarioCarrion/todo-api-microservice-example@67d0742177b5dbc9ddfcddaf4769d814d8ba0d5d
entry_point:
  kind: http_handler
  location: internal/rest/task_handler.go:36-82 (TaskHandler.CreateTask)
  identity: CreateTask HTTP handler (OpenAPI-generated server interface)
question: |
  From the HTTP handler that creates a task, what service and repository
  functions run, and where does the database write happen?
expected:
  - TaskHandler.CreateTask (internal/rest/task_handler.go)
  - service.Task.Create (internal/service/task.go)
  - postgresql.Task.Create (internal/postgresql/task.go)
  - db.Queries.InsertTask (internal/postgresql/db/tasks.sql.go) DB sink
must_not:
  - high-confidence edge from CreateTask directly to elasticsearch/redis/kafka Create only
    (msgBroker.Created is secondary; primary persist is postgresql InsertTask)
  - high-confidence link to DeleteTask / UpdateTask as the create path
tags: [http, db, cross-file, cross-package, search-insufficient]
notes: |
  TaskService is an interface; concrete wiring is in cmd/rest-server.
  Score hit if handler → service.Create → repo.Create → InsertTask is clear.
  msgBroker.Created after persist is optional for hit.
```

```yaml
id: r2-http-delete-task-db
repo: MarioCarrion/todo-api-microservice-example@67d0742177b5dbc9ddfcddaf4769d814d8ba0d5d
entry_point:
  kind: http_handler
  location: internal/rest/task_handler.go:84-95 (TaskHandler.DeleteTask)
  identity: DeleteTask HTTP handler
question: |
  From the HTTP handler that deletes a task, what service and repository
  functions run, and where does the database delete happen?
expected:
  - TaskHandler.DeleteTask (internal/rest/task_handler.go)
  - service.Task.Delete (internal/service/task.go)
  - postgresql.Task.Delete (internal/postgresql/task.go)
  - db.Queries.DeleteTask (internal/postgresql/db/tasks.sql.go) DB sink
must_not:
  - high-confidence path that uses InsertTask / Create for delete
  - high-confidence claim delete only hits search/ES without postgresql DeleteTask
tags: [http, db, cross-file, cross-package, search-insufficient]
notes: |
  Parallel structure to create; good second Go HTTP→DB case for suite volume.
```

```yaml
id: r2-config-db-open
repo: MarioCarrion/todo-api-microservice-example@67d0742177b5dbc9ddfcddaf4769d814d8ba0d5d
entry_point:
  kind: function
  location: cmd/rest-server/main.go:59-81 (run → NewPostgreSQL)
  identity: rest-server run / PostgreSQL open from config
question: |
  How does configuration flow into database connection setup at startup?
expected:
  - envvar.Load (internal/envvar/envvar.go)
  - envvar.New / Configuration.Get for DATABASE_* keys
  - cmd/internal.NewPostgreSQL (cmd/internal/postgresql.go)
  - pgxpool.New / pool.Ping DB open sinks
must_not:
  - claim DB opens without reading DATABASE_HOST (or peer DATABASE_* keys)
tags: [config, db, cross-file, cross-package]
notes: |
  NewPostgreSQL reads DATABASE_HOST, DATABASE_PORT, DATABASE_USERNAME,
  DATABASE_PASSWORD, DATABASE_NAME, DATABASE_SSLMODE via conf.Get.
```

---

### Cases for R3 (go8)

```yaml
id: r3-http-resource-store
repo: gmhafiz/go8@e603f5572d62a3b53cbc7e3bb5bdd63a3dffa203
entry_point:
  kind: http_handler
  location: internal/domain/book/handler/handler.go:42-69 (Handler.Create)
  identity: POST /api/v1/book → book Handler.Create
question: |
  From this HTTP handler, trace through domain/service to the store/DB layer.
expected:
  - book/handler.Handler.Create
  - usecase.BookUseCase.Create (internal/domain/book/usecase/usecase.go)
  - repository.bookRepository.Create (internal/domain/book/repository/postgres.go)
  - sqlx QueryRowContext with InsertIntoBooks (INSERT INTO books …) DB sink
must_not:
  - high-confidence path that only hits ent-generated BookCreate for this handler
    (book domain here uses sqlx repository, not ent BookCreate)
  - high-confidence edge to author repository Create as the book create path
tags: [http, db, cross-file, cross-package, search-insufficient]
notes: |
  Chi route registration in domain register helpers; framework entry is material.
  After Create, usecase also calls bookRepo.Read — optional for hit if Create+INSERT present.
```

```yaml
id: r3-http-book-get-store
repo: gmhafiz/go8@e603f5572d62a3b53cbc7e3bb5bdd63a3dffa203
entry_point:
  kind: http_handler
  location: internal/domain/book/handler/handler.go:81-100 (Handler.Get)
  identity: GET /api/v1/book/{bookID} → book Handler.Get
question: |
  From the get-book-by-id HTTP handler, trace through usecase to the store read.
expected:
  - book/handler.Handler.Get
  - usecase.BookUseCase.Read
  - repository.bookRepository.Read
  - sqlx GetContext with SelectBookByID DB sink
must_not:
  - high-confidence path that uses InsertIntoBooks for this read handler
  - high-confidence edge to authentication repository as the book get path
tags: [http, db, cross-file, cross-package, search-insufficient]
notes: |
  Second Go case on R3 for suite volume; simpler than Create (no write).
```

---

### Cases for R4 (Spring Boot RealWorld)

```yaml
id: r4-http-create-article-db
repo: raeperd/realworld-springboot-java@07e3d0c2229ce931b067a6f835e9b1419d096dcd
entry_point:
  kind: http_handler
  location: src/main/java/io/github/raeperd/realworld/application/article/ArticleRestController.java:25-30 (postArticle)
  identity: POST /articles → ArticleRestController.postArticle
question: |
  From the HTTP handler that creates an article, trace through domain/service
  to the repository persistence sink.
expected:
  - ArticleRestController.postArticle (application/article/ArticleRestController.java)
  - ArticleService.createNewArticle (domain/article/ArticleService.java)
  - User.writeArticle (domain/user/User.java) — domain entity factory on create path
  - ArticleRepository.save (domain/article/ArticleRepository.java) DB sink
must_not:
  - high-confidence path through deleteArticleBySlug or GET article handlers as the create path
  - high-confidence claim create always skips ArticleRepository.save when persistence runs
tags: [http, db, cross-file, cross-package, framework, search-insufficient]
notes: |
  Spring @RestController + @PostMapping entry; constructor-injected ArticleService.
  TagService.reloadAllTagsIfAlreadyPresent is secondary; primary persist is articleRepository.save.
  Hand-labeled at pin; product proof on [`eval/fixtures/r4-spring-slice/`](../eval/fixtures/r4-spring-slice/) — [P18_PATH_FIDELITY.md](./P18_PATH_FIDELITY.md).
```

```yaml
id: r4-http-login-db
repo: raeperd/realworld-springboot-java@07e3d0c2229ce931b067a6f835e9b1419d096dcd
entry_point:
  kind: http_handler
  location: src/main/java/io/github/raeperd/realworld/application/user/UserRestController.java:34-38 (loginUser)
  identity: POST /users/login → UserRestController.loginUser
question: |
  From the HTTP login handler, trace to user lookup and credential verification
  before token issuance.
expected:
  - UserRestController.loginUser (application/user/UserRestController.java)
  - UserService.login (domain/user/UserService.java)
  - UserRepository.findFirstByEmail (domain/user/UserRepository.java) DB read sink
  - User.matchesPassword (domain/user/User.java) — password check on login path
must_not:
  - high-confidence path through signUp / POST /users as the login path
  - high-confidence claim login succeeds without findFirstByEmail when email lookup always runs
  - high-confidence path that only hits JWT serialization with no user lookup
tags: [http, db, cross-file, cross-package, framework, search-insufficient]
notes: |
  Spring @PostMapping("/users/login") entry; JWT issuance (jwtSerializer.jwtFromUser) is
  response shaping after successful login — optional for hit if lookup + password check present.
  Hand-labeled at pin; product proof on [`eval/fixtures/r4-spring-slice/`](../eval/fixtures/r4-spring-slice/) — [P18_PATH_FIDELITY.md](./P18_PATH_FIDELITY.md).
```

---

### Control case (same-file fixture)

```yaml
id: ctrl-same-file-chain
repo: eval/fixtures/same-file-chain (in-tree; not an external pin)
entry_point:
  kind: function
  location: eval/fixtures/same-file-chain/chain.go:Entry
  identity: Entry()
question: |
  Report the call chain from Entry to SinkDB.
expected:
  - Entry → Mid → SinkDB (same file chain.go)
must_not:
  - miss the only chain in this three-function file
  - invent cross-package edges for this fixture
tags: [same-file, db]
notes: |
  If this misses, extraction is broken; do not interpret other scores.
```

---

## Candidate cases (R5–R6 pinned; labels in P19)

Repos pinned in 0.3.0; R4 ready-for-scoring (P18 scopes 955–956); harness wiring for R5–R6 in P19:

- ~~`r4-http-create-article-db`, `r4-http-login-db`~~ — **ready-for-scoring** (P18 scopes 955–956); product proof on `r4-spring-slice`
- `r5-http-create-article-db`, `r5-name-collision-guard` (**P19**)
- `r6-http-create-article-db` (**P19**, JS parity)

---

## Coverage matrix (0.2.0 scored set)

| Case ID | http | db | config | cross-file | framework | name-collision | search-insufficient |
|---------|------|----|--------|------------|-----------|----------------|---------------------|
| r1-http-login-db | ✓ | ✓ | ✓ | ✓ | ✓ | | ✓ |
| r1-http-create-item-db | ✓ | ✓ | | ✓ | ✓ | | ✓ |
| r1-config-settings | | ✓ | ✓ | ✓ | | | |
| r2-http-create-task-db | ✓ | ✓ | | ✓ | | | ✓ |
| r2-http-delete-task-db | ✓ | ✓ | | ✓ | | | ✓ |
| r2-config-db-open | | ✓ | ✓ | ✓ | | | |
| r3-http-resource-store | ✓ | ✓ | | ✓ | | | ✓ |
| r3-http-book-get-store | ✓ | ✓ | | ✓ | | | ✓ |
| ctrl-same-file-chain | | ✓ | | | | | |

Name-collision column empty for R1–R3 scored set — dedicated case scheduled under P19 (`r5-name-collision-guard`).

---

## Labeled vs product-proven

Suite pins (full R1–R3 SHAs) remain scoring ground truth. Product proofs often run on smaller committed fixtures that model the same pressure (e.g. chi-sqlx Create for `r3-http-resource-store`).

| Case | Suite status | Product status | Proof / deferral |
|------|--------------|----------------|------------------|
| `ctrl-same-file-chain` | labeled | **proven** | [`test_control_path_hit_clean`](../tests/test_mcp_path_tool.py); store proof in [`test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py) |
| `r1-http-login-db` | labeled | **proven** (slice) | [`test_r1_login_path_reaches_authenticate_and_security`](../tests/test_r1_fastapi_labels.py) on [`eval/fixtures/r1-fastapi-slice/`](../eval/fixtures/r1-fastapi-slice/) |
| `r1-http-create-item-db` | labeled | **proven** (slice) | [`test_r1_create_item_path_has_session_writes`](../tests/test_r1_fastapi_labels.py) |
| `r1-config-settings` | labeled | **proven** (slice) | [P10_PATH_FIDELITY.md](./P10_PATH_FIDELITY.md); [`test_r1_config_path_hit_clean`](../tests/test_r1_fastapi_labels.py); store twin [`test_store_r1_config_path_hit_clean`](../tests/test_mcp_structure_store.py) |
| `r2-http-create-task-db` | labeled | **proven** (slice) | Wired r2-slice create path: [`test_r2_wired_create_path_hit_clean`](../tests/test_mcp_path_tool.py); store twin in [`test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py) |
| `r2-http-delete-task-db` | labeled | **proven** (slice) | Wired r2-slice delete path: [`test_r2_wired_delete_path_hit_clean`](../tests/test_mcp_path_tool.py); store twin [`test_store_r2_wired_delete_path_hit_clean`](../tests/test_mcp_structure_store.py) |
| `r2-config-db-open` | labeled | **proven** (slice) | [P10_PATH_FIDELITY.md](./P10_PATH_FIDELITY.md); [`test_r2_config_path_hit_clean`](../tests/test_mcp_path_tool.py); store twins in [`test_mcp_structure_store.py`](../tests/test_mcp_structure_store.py) |
| `r3-http-resource-store` | labeled (pinned go8) | **proven** (chi-sqlx Create analogue) | [R3_PATH_FIDELITY.md](./R3_PATH_FIDELITY.md); [`test_chi_create_path_hit_clean`](../tests/test_mcp_path_tool.py) |
| `r3-http-book-get-store` | labeled | **proven** (chi-sqlx Get analogue) | [P9_PATH_FIDELITY.md](./P9_PATH_FIDELITY.md); [`test_chi_get_path_hit_clean`](../tests/test_mcp_path_tool.py); store twin [`test_store_chi_get_path_hit_clean`](../tests/test_mcp_structure_store.py) |
| `r4-http-create-article-db` | labeled (pinned R4) | **proven** (slice) | [P18_PATH_FIDELITY.md](./P18_PATH_FIDELITY.md); [`test_r4_create_path_hit_clean`](../tests/test_mcp_path_tool.py); store twin [`test_store_r4_create_path_hit_clean`](../tests/test_mcp_structure_store.py) |
| `r4-http-login-db` | labeled (pinned R4) | **proven** (slice) | [P18_PATH_FIDELITY.md](./P18_PATH_FIDELITY.md); [`test_r4_login_path_hit_clean`](../tests/test_mcp_path_tool.py); store twin [`test_store_r4_login_path_hit_clean`](../tests/test_mcp_structure_store.py) |

---

## Scoring reminder

Per `EVALUATION_SUITE.md`, each run records for every case:

- Path recovery: `hit` | `partial` | `miss`
- Misleading risk: `clean` | `noisy` | `misleading`
- Trust: `yes` | `partial` | `no`

Do not reward edge volume. A graph that links every `Create`/`save` to every other same-named symbol should score **misleading**, not hit.

Agent runs must follow the **Agent-behavior evaluation protocol** in `EVALUATION_SUITE.md`.

**Automated structural scoring:** `uv run repomagic-eval` — [P11_EVAL_HARNESS.md](./P11_EVAL_HARNESS.md).

---

## Suite version

```text
suite_version: 0.3.0
status: R1–R4 ready-for-scoring; R5–R6 repos pinned with labels deferred to P19
```

## Changelog

### 0.3.0

- Locked R4 (Java Spring RealWorld), R5 (TS Express RealWorld tip), R6 (classic JS era of same repo)
- Rescheduled name-collision to P19; expanded candidate case IDs
- H1 conveyor: P14 plan → P18 → P19 → P16 → P17 — see [P14_MULTILANG_ENDGAME.md](./P14_MULTILANG_ENDGAME.md)

### 0.2.3

- Product matrix: `r1-config-settings` and `r2-config-db-open` marked proven (P10 scopes 100–112). No pin or hand-label changes.

### 0.2.2

- Product matrix: `r2-http-delete-task-db` and `r3-http-book-get-store` marked proven (P9 scopes 93–97). No pin or hand-label changes.

### 0.2.1

- Clarified ready-for-scoring vs product-proven; added per-case product matrix (P8 scope 85). No pin or hand-label changes.

### 0.2.0

- Pinned R1–R3 to commit SHAs (2026-08 pin walk)
- Hand-labeled 9 scored cases (8 application + ctrl-same-file-chain)
- Added Go cases `r2-http-delete-task-db`, `r3-http-book-get-store`
- Added in-tree control fixture `eval/fixtures/same-file-chain`
- Documented name-collision deferral; R4/R5 remain candidates
- Linked agent-behavior evaluation protocol in EVALUATION_SUITE.md

### 0.1.0-candidates

- Initial candidate repos R1–R5 and case intents
- Instructions for pinning, hand-labeling, tagging, versioning, and readiness checklist added
