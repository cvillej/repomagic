# Project Documentation

High-fidelity program graph for path tracing — project docs.

## Documents

| File | Description |
|------|-------------|
| [CHARTER.md](./CHARTER.md) | Problem definition, success criteria, methodology, measurement, pivot ethos |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | System shape: dual store, agent consumer, confidence vs hypothesis, MCP surfaces, stages |
| [EVALUATION_SUITE.md](./EVALUATION_SUITE.md) | Initial evaluation suite design, scoring, process rules, templates |
| [EVALUATION_CASES.md](./EVALUATION_CASES.md) | Concrete first repos and case candidates (pressures from failure analysis) |
| [FAILURE_ANALYSIS.md](./FAILURE_ANALYSIS.md) | Where existing approaches fail against our criteria; trap list and design implications |
| [AGENT_NOTES.md](./AGENT_NOTES.md) | Schema layout, 3NF policy, configuration, Shape Up tracking conventions for agents |
| [CONFIGURATION.md](./CONFIGURATION.md) | `.env`-first configuration strategy (Python, Docker, future languages) |
| [SHAPEUP.md](./SHAPEUP.md) | Docker Postgres, migrations, and planning CLI for project tracking |

## Status

These documents define the project. Implementation follows the charter and architecture; progress is measured against the evaluation suite. Design choices must confront the failure analysis trap list. Evaluation cases start as candidates until revisions are pinned and paths are hand-labeled.
