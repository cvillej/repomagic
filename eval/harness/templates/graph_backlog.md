# Graph backlog note (template)

Use when Supervisor stop_code is `graph` (not HITL halt).

- **Case:** `<case_id>`
- **Target failure:** `<path_recovery / misleading detail>`
- **Suspected stage:** Extract | Resolve | labels | wiring
- **Evidence:** `eval/harness/runs/<run_id>/evaluation.json`
- **Local repro:** `uv run repomagic-eval --case <case_id>`
- **Decision after fix:** keep | revert | narrow

Record in Shape Up decision log when the fix lands.
