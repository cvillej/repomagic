# P14 — Multi-language H1 endgame (planning)

Planning pitch only: lock suite repos, reshape Shape Up conveyor, kill barium. **Does not** implement Java/TS/JS parsers (P18/P19).

## Problem

EVALUATION_CASES deferred R4/R5 without chosen repos or SHAs. The old P14 scope (“pin R4/R5”) had no language packs on the conveyor. Barium (`H3-barium`) lingered as optional deferred work without suite consumers.

## Solution

1. Lock **R4–R6** evaluation repos with commit SHAs in [EVALUATION_CASES.md](./EVALUATION_CASES.md).
2. Reshape H1 conveyor: **P14 → P18 → P19 → P16 → P17**.
3. Kill **H3-barium**; update [DELIVERY_AND_GAPS.md](./DELIVERY_AND_GAPS.md).
4. Seed P18/P19 with STOPPED scopes on `cycle-7-post-p7-backlog`.

## Locked repos

| Slot | Repo | Pin | Language |
|------|------|-----|----------|
| R4 | [raeperd/realworld-springboot-java](https://github.com/raeperd/realworld-springboot-java) | `07e3d0c2229ce931b067a6f835e9b1419d096dcd` | Java |
| R5 | [gothinkster/node-express-realworld-example-app](https://github.com/gothinkster/node-express-realworld-example-app) | `30b68e1e881462b2f4164ea09ab4c4f5699c7b0b` | TypeScript |
| R6 | same repo, classic JS era | `2ee9337b777677b9bab841cad8172ff54ada373c` | JavaScript |

R1–R3 unchanged. Candidate case IDs: `r4-http-create-article-db`, `r4-http-login-db`, `r5-http-create-article-db`, `r5-name-collision-guard`, `r6-http-create-article-db`.

## Conveyor after P14

```text
P14 (plan) → P18 (Java) → P19 (TS/JS) → P16 (Zoekt incr) → P17 (Zoekt cross-repo) → idle
```

## No-gos

- Implementing language packs in P14 (P18/P19 own that)
- NestJS RealWorld as first TS pack
- Reviving barium without a new pitch
- Equal depth on all five languages day one

## Done when

- R4–R6 pinned in EVALUATION_CASES; suite_version 0.3.0
- Shape Up: P14 redefined; P18/P19 seeded; edges verified; H3-barium killed
- DELIVERY_AND_GAPS + MVP/CHARTER/AGENT_NOTES/SHAPEUP conveyor updated
- `uv run repomagic-shapeup next` points at first open P14 planning scope (then P18 after closeout)
