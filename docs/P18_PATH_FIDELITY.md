# R4 path fidelity contract (P18 shipped)

## Purpose

Define the **Java Spring RealWorld R4 path proof** for pitch **P18**. Shipped on `cycle-7-post-p7-backlog` (scopes 953–956): Java parse/extract/resolve pipeline, Spring entry/sink heuristics, `r4-spring-slice` fixture, suite wiring, constructor `FieldBinding` wiring, in-memory MCP `path` hit+clean, and the same bar via Neo4j after ingest.

P7/P9/P10 shipped Go and Python path proofs on fixture slices. P18 closes the Java HTTP→DB suite pressure for **create** and **login** on the Spring slice.

## Shipped Create path

| Layer | Symbol / location |
|-------|-------------------|
| HTTP entry | `ArticleRestController.postArticle` |
| Service | `ArticleService.createNewArticle` |
| DB sink | `ArticleRepository.save` (Spring Data repository method) |

**Confident chain:** postArticle → createNewArticle → save (2 hops).

**Clean bar:** every hop is `CONFIDENT`; no `name_heuristic` on the path; no high-confidence edge through `deleteArticleBySlug` or `getArticleBySlug`; constructor wiring (`ArticleService`, `ArticleRepository`) resolves without spurious unresolved notes on the path.

| Proof | Test | Fixture |
|-------|------|---------|
| In-memory MCP `path` | [`test_r4_create_path_hit_clean`](../tests/test_mcp_path_tool.py) | [`eval/fixtures/r4-spring-slice/`](../eval/fixtures/r4-spring-slice/) |
| Neo4j after ingest | [`test_store_r4_create_path_hit_clean`](../tests/test_mcp_structure_store.py) | same fixture via `ingest_repo` |
| Eval harness | `uv run repomagic-eval --case r4-http-create-article-db` | [`eval/suite.yaml`](../eval/suite.yaml) |

## Shipped Login path

| Layer | Symbol / location |
|-------|-------------------|
| HTTP entry | `UserRestController.loginUser` |
| Service | `UserService.login` |
| DB sink | `UserRepository.findFirstByEmail` (Spring Data repository read) |

**Confident chain:** loginUser → login → findFirstByEmail (2 hops).

**Clean bar:** every hop is `CONFIDENT`; no `name_heuristic` on the path; no high-confidence edge through `signUp`; constructor wiring resolves without spurious unresolved notes on the path.

| Proof | Test | Fixture |
|-------|------|---------|
| In-memory MCP `path` | [`test_r4_login_path_hit_clean`](../tests/test_mcp_path_tool.py) | [`eval/fixtures/r4-spring-slice/`](../eval/fixtures/r4-spring-slice/) |
| Neo4j after ingest | [`test_store_r4_login_path_hit_clean`](../tests/test_mcp_structure_store.py) | same fixture via `ingest_repo` |
| Eval harness | `uv run repomagic-eval --case r4-http-login-db` | [`eval/suite.yaml`](../eval/suite.yaml) |

Entry/sink **labels** for Spring controller + repository sink live in [`tests/test_spring_entry_sink_labels.py`](../tests/test_spring_entry_sink_labels.py); the path bar above is the product proof.

## Fixture (as-built)

[`eval/fixtures/r4-spring-slice/`](../eval/fixtures/r4-spring-slice/) models suite-shaped Spring layering without pinning full R4:

| Layer | Status |
|-------|--------|
| HTTP entry | `@RestController` + `@PostMapping` handlers |
| Service | Constructor-injected domain services |
| Repository | Spring Data `Repository` interfaces with `save` / `findFirstByEmail` |
| must_not pressure | alternate handlers (`signUp`, `deleteArticleBySlug`, `getArticleBySlug`) not on scored paths |

Wiring uses Spring constructor assignments (`this.field = param`) emitted as `FieldBinding` in [`src/repomagic/stages/java/wiring.py`](../src/repomagic/stages/java/wiring.py); resolve consults bindings for interface-typed fields.

## Cuts / deferred

| Item | Disposition |
|------|-------------|
| Pinned full R4 smoke | **Cut** — product proof on `r4-spring-slice` only |
| Every Spring DI variant (@Autowired field, setter injection) | **Cut** — constructor wiring only in v0 |
| Gradle/Maven build graph | **Out** (pitch no-go) |
| TS/JS RealWorld (R5/R6) | **P19** |
| Barium | **Killed** |

Suite cases `r4-http-create-article-db` and `r4-http-login-db` (pinned R4 SHAs) are the labeled suite analogues; product proof is on `r4-spring-slice` only. Full labeled-vs-proven matrix: [EVALUATION_CASES.md](./EVALUATION_CASES.md) § Labeled vs product-proven.

## Out of scope (P18 no-gos)

Barium; NestJS; TS/JS (P19); Zoekt scale (P16/P17); full Gradle/build variants.

## Done when (pitch P18 — complete)

- Java `stages/java` parse/extract/resolve + dispatch (scope 953)
- Spring entry/sink heuristics + R4 hand-labels (scope 954)
- R4 fixture + suite.yaml + READY_CASE_IDS; cases hit under `repomagic-eval` (scope 955)
- Spring constructor `FieldBinding` wiring; MCP + Neo4j path proofs; docs sync (scope 956)

## Related

- [EVALUATION_CASES.md](./EVALUATION_CASES.md) — suite YAML for R4
- [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md) — Spring entry + repository sink heuristics
- [STAGE_IR.md](./STAGE_IR.md) — Java extract/resolve + FieldBinding
- [INGEST_CLI.md](./INGEST_CLI.md) — operator ingest (P6 shipped)
- [MVP.md](./MVP.md) — current H1 wedge
