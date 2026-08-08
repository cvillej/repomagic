# Project Documentation

High-fidelity program graph for path tracing — project docs.

**Project plan (source of truth):** Postgres `shapeup` schema via `uv run repomagic-shapeup status`. Do not maintain a parallel markdown roadmap.

## Product

| File | Description |
|------|-------------|
| [CHARTER.md](./CHARTER.md) | Problem definition, success criteria, methodology, measurement, pivot ethos |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | System shape: dual store (target), agent consumer, confidence vs hypothesis, stages |
| [FAILURE_ANALYSIS.md](./FAILURE_ANALYSIS.md) | Where existing approaches fail; trap list and design implications |
| [MVP.md](./MVP.md) | **Current H1 wedge:** Go-first tracer, kill criteria, deferrals |

## Evaluation

| File | Description |
|------|-------------|
| [EVALUATION_SUITE.md](./EVALUATION_SUITE.md) | Suite design, scoring, process rules, templates |
| [EVALUATION_CASES.md](./EVALUATION_CASES.md) | Pinned R1–R3 cases + control (`suite_version` 0.2.0 ready-for-scoring) |

## Planning and process

| File | Description |
|------|-------------|
| [SHAPEUP.md](./SHAPEUP.md) | Shape Up CLI, cycles, bets; plan lives in DB |

## Engineering ops

| File | Description |
|------|-------------|
| [CONFIGURATION.md](./CONFIGURATION.md) | `.env`-first configuration (Python, Docker) |
| [AGENT_NOTES.md](./AGENT_NOTES.md) | Conventions for agents: schema layout, 3NF, config, Shape Up |

## Status

- **Planning:** P0 substrate and P2 MVP/docs shipped. `cycle-1-eval-mvp` building: P1 eval suite. P3 shaping in `cycle-2-tracer-shaping`.
- **Product docs:** Charter and architecture describe target system; [MVP.md](./MVP.md) defines current H1 wedge.
- **Eval:** [EVALUATION_CASES.md](./EVALUATION_CASES.md) `0.2.0` ready-for-scoring (R1–R3 pinned + labeled; R4/R5 and name-collision deferred). Agent protocol in [EVALUATION_SUITE.md](./EVALUATION_SUITE.md).
- **Config:** `.env` at repo root; see [CONFIGURATION.md](./CONFIGURATION.md).

Check live plan: `uv run repomagic-shapeup status` and `uv run repomagic-shapeup next`.
