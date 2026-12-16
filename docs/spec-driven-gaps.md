# Spec-driven development: gaps

Recorded on 2026-11-16, measured against the usual spec-driven flow (requirements, design, tasks, with the spec kept as the source of truth). `ws` is strong from tasks onward: a fixed plan shape, scope rules, acceptance with `expect`, commands that really run, baselines and binding decisions. The gaps sit before that and after a workstream closes.

| # | Gap | Where it shows | One way to close it |
|---|---|---|---|
| 1 | No spec of the system that outlives a workstream (**closed** for specs, links and status; close doesn't rewrite spec text, [0024](decisions/0024-epics.md)) | `PLAN.md` is per workstream and immutable; behaviour lives in code plus `DECISIONS.md` files and `docs/decisions/` | A repo-level spec that closing a workstream updates. Reverses "each fact has one home" for that layer, so it is a design call |
| 2 | No requirements layer (**closed**, [0021](decisions/0021-plan-quality.md)) | Plans go Context, Traps, Design, Tasks; `findings` cite only `T` and `D` sections | Numbered requirements (`R1`) in the plan shape, cited by tasks |
| 3 | Checks run one way only (**closed** for requirements; traps and designs only warn, [0021](decisions/0021-plan-quality.md)) | `plan.citation_warning` (`src/workstream/plan.py:89`) catches a citation of a missing section, not a design section, scope item or outcome no task covers | Reverse coverage checks in `ws seed` and `ws validate` |
| 4 | Most acceptance is judged by reading prose (**closed** for tasks whose kind must state cases; a skipped test or one weaker than its case still passes, [0022](decisions/0022-acceptance-cases.md)) | `evidence check` only needs something quoted after `->` (`src/workstream/evidence.py:183`); mbz_feedback D001 ruled out comparing results to worded acceptance automatically | Require each quote to appear in a recorded `ws verify` log for the same tree, unless `manual`; a `test` acceptance kind |
| 5 | An approved plan can't be amended | Corrections arrive as `ws update --because`, proposed decisions or blocked tasks; the Design section is never revised and there is no replan step | A recorded plan revision with a reason and re-approval |
| 6 | Approval leaves no record (**closed** for the record; no plan review step, [0021](decisions/0021-plan-quality.md)) | Approval happens in chat; only the `<id>: plan` commit remains, and `ws-review` covers tasks only | Record approver, date and plan hash at seed; a plan review step before seeding |
| 7 | Project-wide principles aren't managed | `ws decisions` reads one workstream's log (`src/workstream/cli.py:799`) | A cross-workstream decisions query, checked when planning |
| 8 | No drift check after close | A closed workstream's acceptance never runs again | A regression set of proofs later work must keep passing |
| 9 | Open questions aren't state (**closed**, [0021](decisions/0021-plan-quality.md)) | Answers go into a free-text `ws-decisions` block; `needsUserDecision` is a bare boolean (`src/workstream/graph.py:105`) | An open-questions block that blocks seeding, and `needsUserDecision` naming its question so `ws decide` releases it |

Planning quality (gaps 2, 3, 5, 6 and 9) is the first focus.

Workstream `plan_quality` closed gaps 2, 3, 6 and 9 with mechanical checks on plans ([0021](decisions/0021-plan-quality.md)). Gap 5 (plan amendment) and the plan review step in gap 6 were left out by its scope (D001).

Workstream `acceptance_cases` closed gap 4 with cases approved in the plan and linked to tests that `ws verify` runs ([0022](decisions/0022-acceptance-cases.md)). It doesn't cover other items, `manual` confirmation or rerunning cases after close (gap 8). Workstream `review_loop` added red-before-green: with `[cases] tests` set, each linked test must also fail on the task's base ([0030](decisions/0030-review-loop.md)).

Workstream `epics` closed gap 1 with epics and features: Markdown specs in `epics/` that outlive a workstream, linked from its registry row, with rules a worker's brief carries. Closing a workstream marks the features it implemented done and records which workstream built each ([0024](decisions/0024-epics.md)). Close doesn't revise a spec's text, and a closed workstream's proofs still never rerun (gap 8). Plan amendment (gap 5) stays open.
