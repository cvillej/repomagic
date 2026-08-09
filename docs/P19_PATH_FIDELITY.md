# R5/R6 path fidelity contract (P19 shipped)

## Purpose

Define the **TypeScript/JavaScript Express RealWorld R5/R6 path proof** for pitch **P19**. Shipped on `cycle-7-post-p7-backlog` (scopes 957–960): TS/JS parse/extract/resolve pipeline (`tree-sitter-typescript` for `.ts` and `.js`), Express entry + Prisma/Mongoose sink heuristics, `r5-express-slice` / `r6-express-slice` fixtures, suite wiring, import-aware resolve (name-collision guard), in-memory MCP `path` hit+clean, and the same bar via Neo4j after ingest.

## Shipped R5 Create path (TypeScript + Prisma)

| Layer | Symbol / location |
|-------|-------------------|
| HTTP entry | `postArticleHandler` (`article.controller.ts`) |
| Service | `createArticle` (import-resolved from `article.service.ts`) |
| DB sink | `prisma.article.create` (Prisma client call site) |

**Confident chain:** postArticleHandler → createArticle (1 hop) + Prisma CREATE sink on service.

**Clean bar:** hop is `CONFIDENT` via `import_resolved`; no `name_heuristic`; no edge through `deleteArticle` or decoy `createArticle`.

| Proof | Test | Fixture |
|-------|------|---------|
| In-memory MCP `path` | [`test_r5_create_path_hit_clean`](../tests/test_mcp_path_tool.py) | [`eval/fixtures/r5-express-slice/`](../eval/fixtures/r5-express-slice/) |
| Neo4j after ingest | [`test_store_r5_create_path_hit_clean`](../tests/test_mcp_structure_store.py) | same fixture via `ingest_repo` |
| Eval harness | `uv run repomagic-eval --case r5-http-create-article-db` | [`eval/suite.yaml`](../eval/suite.yaml) |

## Shipped R5 Name-collision guard

Same entry as create; fixture adds [`decoy.service.ts`](../eval/fixtures/r5-express-slice/src/app/routes/decoy/decoy.service.ts) with a same-named `createArticle` export. Resolve must bind the controller call via **import proof** to `article.service.createArticle`, not name-only decoy match.

| Proof | Case ID |
|-------|---------|
| Eval harness | `r5-name-collision-guard` |
| must_not | `decoy`, `deleteArticle` |

## Shipped R6 Create path (classic JavaScript + Mongoose)

| Layer | Symbol / location |
|-------|-------------------|
| HTTP entry | `postArticleHandler` (`routes/api/articles.js`) |
| DB sink | `article.save()` (Mongoose model instance method) |

**Confident bar:** entry → in-handler `article.save()` sink (`mongoose_model_method`); no `name_heuristic`.

| Proof | Test | Fixture |
|-------|------|---------|
| In-memory MCP `path` | [`test_r6_create_path_hit_clean`](../tests/test_mcp_path_tool.py) | [`eval/fixtures/r6-express-slice/`](../eval/fixtures/r6-express-slice/) |
| Neo4j after ingest | [`test_store_r6_create_path_hit_clean`](../tests/test_mcp_structure_store.py) | same |
| Eval harness | `uv run repomagic-eval --case r6-http-create-article-db` | [`eval/suite.yaml`](../eval/suite.yaml) |

## Fixtures (as-built)

Product proof on committed slices (not full pinned R5/R6 repos):

- [`eval/fixtures/r5-express-slice/`](../eval/fixtures/r5-express-slice/) — Express controller/service + Prisma stub; optional decoy module for collision case
- [`eval/fixtures/r6-express-slice/`](../eval/fixtures/r6-express-slice/) — classic Express router + Mongoose `Article.save` pressure

Pinned upstream SHAs remain in [EVALUATION_CASES.md](./EVALUATION_CASES.md); slices are suite-shaped analogues (same cut as P18 `r4-spring-slice`).

## Cuts / deferred

| Item | Disposition |
|------|-------------|
| Pinned full R5/R6 smoke | **Cut** — product proof on fixture slices only |
| NestJS RealWorld | **Out** (pitch rabbit hole) |
| Separate JS grammar | **Out** — one `tree-sitter-typescript` pipeline for `.ts`/`.js` |
| Zoekt scale (P16/P17) | **Deferred** |

## Out of scope (P19 no-gos)

Barium; NestJS; Zoekt P16/P17; full pinned-repo smoke as product proof.

## Done when (pitch P19)

- TS/JS `stages/typescript` + dispatch (scope 957)
- Express/Prisma/Mongoose labels + R5/R6 hand-labels + name-collision (scope 958)
- R5/R6 fixtures + suite.yaml + READY_CASE_IDS (scope 959)
- MCP + Neo4j + eval proofs; docs sync (scope 960)

## Related

- [EVALUATION_CASES.md](./EVALUATION_CASES.md) — R5/R6 pins and coverage matrix
- [ENTRY_SINK_DISCOVERY.md](./ENTRY_SINK_DISCOVERY.md) — Express + Prisma/Mongoose heuristics
- [P18_PATH_FIDELITY.md](./P18_PATH_FIDELITY.md) — prior language-pack proof pattern
