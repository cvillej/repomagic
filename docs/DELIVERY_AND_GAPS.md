# Delivery and gaps

Single map of **shipped** vs **H1 conveyor** vs **killed** work. Authoritative ordering: `uv run repomagic-shapeup next`.

## H1 finish line

Multi-language product complete on the H1 conveyor:

1. ~~**P14** — multi-lang endgame plan + suite lock-in (R4–R6 pins, conveyor reshape)~~ **Shipped**
2. ~~**P18** — Java language pack + Spring RealWorld (R4)~~ **Shipped**
3. ~~**P19** — TypeScript/JavaScript pack (R5 TS + R6 classic JS; name-collision)~~ **Shipped**
4. ~~**P16** — incremental Zoekt indexing~~ **Shipped**
5. ~~**P17** — cross-repo Zoekt search~~ **Shipped** ([P17_ZOEKT_CROSS_REPO.md](./P17_ZOEKT_CROSS_REPO.md); commit-aware cut → **P20** H2)

**P20** commit-aware Zoekt **shipped** — [P20_ZOEKT_COMMIT_AWARE.md](./P20_ZOEKT_COMMIT_AWARE.md). Post-P20 conveyor **P21→P22→P23** is seeded on `cycle-9-post-p20-backlog`. H3-vision remains strategic north star (not on conveyor).

## Language matrix

| Language | Tracer / eval | Suite repo | Status |
|----------|---------------|------------|--------|
| Go | Shipped (P3, P7, P9) | R2, R3 | **Product-proven** on fixtures |
| Python | Shipped (P4, P10) | R1 | **Product-proven** on fixtures |
| Java | Shipped (P18) | R4 (pinned) | **Product-proven** on `r4-spring-slice` |
| TypeScript | **Shipped (P19)** | R5 (pinned) | [`P19_PATH_FIDELITY.md`](./P19_PATH_FIDELITY.md) |
| JavaScript | **Shipped (P19)** | R6 (pinned) | [`P19_PATH_FIDELITY.md`](./P19_PATH_FIDELITY.md) |

## Shipped (H1, not reopened)

| Pitch | Deliverable |
|-------|-------------|
| P0–P4 | Substrate, eval suite R1–R3, Go tracer, FastAPI pack |
| P5–P7 | Dual store, ingest CLI, R3 Create path proof |
| P8–P11 | Docs hygiene, R2 delete/R3 Get, config pack, eval harness |
| P12 | Zoekt operator hardening — [P12_ZOEKT_HARDENING.md](./P12_ZOEKT_HARDENING.md) |
| P13 | Inventory MCP extensions — [P13_INVENTORY_GRAPH_EXTENSIONS.md](./P13_INVENTORY_GRAPH_EXTENSIONS.md) |
| P14 | Multi-lang endgame plan + R4–R6 lock — [P14_MULTILANG_ENDGAME.md](./P14_MULTILANG_ENDGAME.md) |
| P15 | Dev harness loop — [DEV_HARNESS_LOOP.md](./DEV_HARNESS_LOOP.md) |
| P18 | Java stages + Spring pack + R4 suite-ready — [P18_PATH_FIDELITY.md](./P18_PATH_FIDELITY.md) |
| P19 | TS/JS stages + Express pack + R5/R6 — [P19_PATH_FIDELITY.md](./P19_PATH_FIDELITY.md) |
| P16 | Incremental Zoekt (cheap reindex + skip) — [P16_INCREMENTAL_ZOEKT.md](./P16_INCREMENTAL_ZOEKT.md) |
| P17 | Cross-repo Zoekt search — [P17_ZOEKT_CROSS_REPO.md](./P17_ZOEKT_CROSS_REPO.md) |
| P20 | Commit-aware Zoekt search — [P20_ZOEKT_COMMIT_AWARE.md](./P20_ZOEKT_COMMIT_AWARE.md) |

## H1 conveyor (remaining)

Post-P20 track on `cycle-9-post-p20-backlog`:

1. **P21** — Neo4j `:IMPORTS` graph edges — [P21_GRAPH_IMPORTS.md](./P21_GRAPH_IMPORTS.md)
2. **P22** — dev harness Labeler fleet — [P22_LABELER_FLEET.md](./P22_LABELER_FLEET.md)
3. **P23** — NestJS RealWorld language pack (R7)

Conveyor **P14 → P18 → P19 → P16 → P17 → P20** is complete.

## Killed / out of plan

| Item | Decision |
|------|----------|
| **H3-barium** | Runtime barium enrichment removed from product plan. Do not revive without a new explicit pitch. Reserved `method=barium_confirmed` in contracts stays documentary only. |

## Intentionally unpitched (post-H1)

- H3-vision (“trusted senior-engineer path tracer”) — quality bar, not a scoped build
- Neo4j GDS analytics; numeric confidence; `:CONTAINS` / `:ENTRY_REACHES` beyond P21 appetite
- NestJS or additional RealWorld variants beyond P23 (R7)

## Suite instrument

- R1–R4: ready-for-scoring + product-proven on fixtures — [EVALUATION_CASES.md](./EVALUATION_CASES.md)
- R5–R6: **ready-for-scoring** (suite 0.3.0); product proof on fixture slices ([P19_PATH_FIDELITY.md](./P19_PATH_FIDELITY.md))
