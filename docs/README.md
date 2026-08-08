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
| [EVALUATION_CASES.md](./EVALUATION_CASES.md) | Candidate repos and cases (`0.1.0-candidates` until P1 completes) |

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

- **Planning:** Shape Up substrate shipped (P0). Active shaping: `cycle-1-eval-mvp` (P1 eval suite + P2 docs/MVP). P3 shaping in `cycle-2-tracer-shaping`.
- **Product docs:** Charter and architecture describe target system; [MVP.md](./MVP.md) defines current H1 wedge.
- **Eval:** Cases are candidates until P1 pins R1–R3 and hand-labels paths.
- **Config:** `.env` at repo root; see [CONFIGURATION.md](./CONFIGURATION.md).

Check live plan: `uv run repomagic-shapeup status` and `uv run repomagic-shapeup next`.
