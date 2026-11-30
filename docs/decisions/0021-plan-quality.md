# 0021: plan_quality makes a plan's requirements, approval and open questions mechanical

Workstream `plan_quality`, 2026-11-30. It closes gaps 2, 3, 6 and 9 of [spec-driven-gaps](../spec-driven-gaps.md) with checks the CLI runs on a plan, and nothing that judges prose. Scope was approved by the owner as D001.

## What changed

- **Requirements** (PQ-01, gap 2 and 3). A plan states `### R1: <one line>` requirements, and tasks cite them in `findings`. On a standard or full tier, `ws seed --from-plan` refuses a plan with none, or with one no task cites. Uncited traps and designs only warn. A lite plan may leave requirements out, but one it states and no task cites warns (D002). A finding cites an id by its text before any colon (D003).
- **Approval** (PQ-02, gap 6). Seeding from a plan needs `--approved-by WHO`. The queue keeps a `plan` record with who, the date and a hash of the `PLAN.md` written, and D001 ends with "Approved by WHO on DATE." (D004). `ws validate` warns when `PLAN.md` no longer matches its hash (D006). A lite plan with no decisions keeps its approval only in the queue (D005).
- **Open questions** (PQ-03, PQ-04, gap 9). A `ws-open` block of `Qn: question` lines becomes open decisions after D001 (D007, D009). A task that waits on one names it in `awaits`; seed rewrites the Q id to the D id and sets `needsUserDecision` (D010). Seed refuses a question nobody awaits, an unknown question, and a bare `needsUserDecision`. `ws validate` reports awaits naming a decision the log lacks (D008). `ws decide --closes` releases each task left waiting on nothing open, keeping its `awaits` (D011, D012).
- **Planner text** (PQ-05). The protocol's plan-shape and task-schema, both plan templates and the `ws-plan` skill describe the above. The planner stays within its context budget (1644 of 3000 on Claude Code).
- **A `plan` eval scenario** (PQ-06). A real agent plans a small workstream; the check requires a seeded, approved plan, nothing started, and nothing changed outside `workstreams/` (D015, D016).

## The whole run

- The plan's end-to-end steps ran with the real CLI on a scratch repo. Seed refused each bad plan: "the plan states no requirements", "no task cites requirement R2 in its findings", "seeding from a plan needs --approved-by WHO", "no task awaits open question Q1", and "E-01: needsUserDecision with nothing in awaits". A good plan with one open question seeded; `ws wave` held the awaiting task, `ws decide --closes D002 --commit` printed "released: E-02", and the next wave offered it. Editing `PLAN.md` gave "PLAN.md changed since it was approved".
- `ws validate` over this repo prints exactly what it printed before the workstream: the closed workstreams gain no warnings.
- `make eval AGENT=claude-code` passes all ten scenarios on Opus 5.5 at medium effort: full, chain, scope, verify, tracking, resume, leftover, text, hook and the new plan (58.7s, $0.39). It cost $3.04 in all.

## Still unproven, or left as is

- No plan review step, no planner guidance beyond describing the checks, and no plan amendment (gap 5): D001 left them out.
- Gap 3 is closed for requirements only; uncited traps and designs warn rather than refuse (D001).
- Copilot evals were not run (D001).
- The `plan` scenario shows an agent following the skill on one small request; it doesn't show the requirements it writes are good ones.
