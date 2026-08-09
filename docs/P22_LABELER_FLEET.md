# Dev harness Labeler fleet (P22)

## Purpose

Shape pitch **P22** — add an automated **Labeler** specialist role to the dev harness so suite labels can flow through typed artifacts and Cursor rules instead of ad-hoc human edits only. Builds on P15 dev harness loop (which cut Labeler agent at scale).

Related: [DEV_HARNESS_LOOP.md](./DEV_HARNESS_LOOP.md), [EVALUATION_CASES.md](./EVALUATION_CASES.md), [P11_EVAL_HARNESS.md](./P11_EVAL_HARNESS.md).

---

## Pitch (locked)

| Field | Value |
|-------|-------|
| Problem | P15 cut automated Labeler at scale; suite labels stay human/HITL only with no Cursor specialist role or typed artifacts for labeling workflow. |
| Solution | Add automated Labeler role to dev harness: Cursor rule, typed artifacts, suite-label workflow, dry-run proof via `repomagic-harness validate`. |
| Appetite | `small_batch` |
| Done when | Labeler harness role + artifacts shipped; validate passes on example; DEV_HARNESS_LOOP and AGENT_NOTES updated. |
| Rabbit holes | LLM auto-patch of Extract/Resolve; product multi-agent answers; Labeler fleet at enterprise scale. |
| No-gos | LLM auto-patch of Extract/Resolve; product multi-agent answers; NestJS pack (P23); barium (killed). |

---

## Appetite (locked)

| In | Out |
|----|-----|
| Cursor Labeler rule (`.cursor/rules/harness-labeler.mdc`) | LLM auto-patch of Extract/Resolve |
| Typed `label.json` artifact schema | Product multi-agent path answers |
| Suite-label workflow integrated with harness validate | Enterprise Labeler fleet at scale |
| Dry-run example demonstrating Labeler stop | Barium (killed) |

**Why this cut:** P15 shipped Explorer/Querier/Evaluator/Supervisor with Labeler as human/HITL only. This bet adds the missing specialist role and artifacts without changing product runtime behavior.

---

## Seeded scopes (Shape Up)

1. **Labeler harness design note** — DEV_HARNESS_LOOP.md delta; cuts from P15 recorded.
2. **Cursor Labeler rule + artifact schema** — harness-labeler.mdc + label.json; align with validate.
3. **Dry-run validate path** — example run demonstrating Labeler stop; validate passes.
4. **Docs closeout P22** — AGENT_NOTES, DEV_HARNESS_LOOP, ARCHITECTURE pointers.

---

## Conveyor position

Post-P20 H1 conveyor: **P21 → P22 → P23**. Authoritative ordering: `uv run repomagic-shapeup next`.
