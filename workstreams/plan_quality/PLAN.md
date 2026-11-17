# Plan quality: plan

## 1. Context

`docs/spec-driven-gaps.md` lists where `ws` falls short of spec-driven development. The user chose to focus on planning quality, and only on mechanical checks: gaps 2, 3, 6 and 9. Past plans went wrong in ways a check can catch. loose_ends was seeded before the user had seen its plan (its D001 and D002). Designs left gaps that workers filled in and recorded, in about 14 of 279 decisions. Plans named outcomes that no task was required to prove. Nothing in a plan says what it is for, as opposed to how it is built. Nothing records that a plan was approved, or detects a `PLAN.md` edited afterwards. Open questions live in prose.

**Outcome:** a plan states numbered requirements that tasks must cite. `ws seed --from-plan` records who approved which text. Open questions become open decisions that hold back exactly the tasks waiting on them until `ws decide` answers them. A real agent following `ws-plan` produces such a plan in a new eval scenario.

**Out of scope:**
- A repo-level spec that outlives workstreams (gaps 1 and 8).
- Amending an approved plan (gap 5).
- Tying evidence to recorded runs (gap 4).
- Cross-workstream decision queries (gap 7).
- A plan-review skill.
- Copilot evals.
- Any change to the four UIs.
- Rewriting closed workstreams.

## 2. Requirements

### R1: a plan states numbered requirements, and every one is cited by a task
On a standard or full tier, seed refuses a plan with no `R` ids, and refuses one with an `R` no task cites in `findings`. Uncited traps and designs only warn. Lite may leave requirements out.

### R2: approval is recorded and later edits are visible
Seed from a plan needs `--approved-by`. The queue keeps who approved, the date and a hash of the `PLAN.md` that was written. `ws validate` warns when `PLAN.md` no longer matches its hash.

### R3: open questions are state, not prose
A plan's `ws-open` block becomes open decisions. A task that waits on one names it in `awaits`, and seed sets its `needsUserDecision`. Seed refuses three things:
- a question nobody waits on;
- a task awaiting an unknown question;
- a bare `needsUserDecision: true` with nothing awaited.

Closing the decision with `ws decide --closes` releases every task that no longer waits on anything open.

### R4: the planner is told, and a real agent shows it follows
The protocol and the `ws-plan` skill describe R1 to R3 within their context budgets. A new `plan` eval scenario passes on Claude Code.

### R5: nothing that exists breaks
The 18 closed workstreams still validate with nothing new to say. The UIs keep reading `needsUserDecision` as a boolean. The other eval scenarios still pass.

## 3. Traps

### T1: `needsUserDecision` is a boolean four UIs read
`graph.actionable` (`src/workstream/graph.py:105`) and `why_not_actionable` (`:150`) branch on it. So do `ui/vscode/src/logic/format.ts`, `ui/jetbrains/.../logic/Format.kt`, `ui/mod/hooks/views/detail.tsx` and `src/workstream/assets/web/logic.js`. Changing its type to a question id breaks all of them. Keep it a boolean that the CLI derives, and put the question ids in a new list field, `awaits`.

### T2: the eval sample and test fixtures cite nothing
`evals/harness.py:67` (`_task`) gives tasks no `findings`, so `T1` and `D-FILES` in the sample `PLAN` (`:77`) are uncited. Plans fed to `--from-plan` also appear in:
- `tests/test_plan_tools.py`
- `tests/test_e2e.py`
- `tests/test_adoption.py`
- `tests/test_protocol.py`
- `tests/test_tasks.py`
- `evals/harness.py:221`

Every one gains an `R` section, citations and `--approved-by` in the task that adds the refusal. `LEFTOVER_PLAN` and `TEXT_PLAN` are built by `.replace` on `PLAN` (`:133`, `:143`), so they follow automatically.

### T3: task ids can look like design ids
The eval's tasks are `D-1` to `D-3`, in a table that `find_section` (`src/workstream/plan.py:74`) also reads as rows. Collect design ids with `D-[A-Z][A-Z0-9-]*` and requirement ids with `R\d+`, as whole words at the start of a heading or a first table cell. Then `D-1` and a task prefix like `R-01` never count.

### T4: validate runs over every workstream, closed ones included
`registry.py:338` already limits its citation check to open tasks through `citation_warning`. Reverse coverage belongs at seed only. The hash check runs only where the queue has an approval record, which no existing queue has. Otherwise every old workstream starts warning.

### T5: `ws decide` writes through two paths
`cmd_decide` (`src/workstream/cli.py:815`) either records with `decisions.record`, or, with `--commit`, goes through `act.commit_decision` (`src/workstream/act.py:234`). That function commits only `DECISIONS.md` and restores only that file on failure. Releasing tasks writes `tasks_list.json` too. Both paths must write both files, and the commit path must commit and restore both.

### T6: open decisions already mean something
`decisions.open_entries` (`src/workstream/decisions.py:66`) and protocol stop rule 9 treat an entry ending `**Open.**` as owed to the user. `ws-open` questions become exactly such entries. Use `render_entry` with the open mark, numbered after D001, and map `Q1` to its `Dnnn` in each task's `awaits` at seed. Don't invent a second kind of open item.

### T7: a lite workstream has no `DECISIONS.md`
`seed_from_plan` (`src/workstream/plan.py:199`) only creates one when there are user decisions, through `decisions.append`. Open questions must create it the same way. The approval record lives in the queue, so lite gets it too.

### T8: a headless agent can't use plan mode or ask questions
Evals run `claude -p` with `acceptEdits` and a fixed tool list (`evals/harness.py:519`). The `plan` scenario's prompt must carry the request, the answers to scope questions and the approval with the approver's name. The check proves what was produced, not the conversation. Every scenario also needs stub behaviours, so `tests/test_evals.py` shows the check can fail.

### T9: skills under `.claude/` are generated
`ws adapt` regenerates them, and a background worker can't edit `.claude/` (copilot_followups D005). The task changing skill text runs in the foreground and ends with `ws adapt claude-code --check` saying OK.

## 4. Design

### D-REQS: requirement ids and reverse coverage in `plan.py`
`plan.section_ids(text, pattern)` returns ids in order from headings and first table cells outside fences, reusing `_outside_fences`, `HEADING_RE` and `TABLE_ROW_RE`. `seed_from_plan` then checks coverage, honouring the tier:
- **Errors,** joined into the existing "the plan's tasks have problems" refusal: no `R` on standard or full, or an `R` no new task cites.
- **Warnings:** an uncited `T` or `D-` section.

Tested in `SeedFromPlanTests` (`tests/test_plan_tools.py:112`). Rejected: matching `inScope` strings against tasks, which is fuzzy and judges prose.

### D-APPROVE: approval in the queue envelope
`ws seed --from-plan` takes `--approved-by WHO` and refuses without it. The queue gets `"plan": {"approvedBy", "approvedAt", "sha256"}`, where the hash covers the `PLAN.md` text written. `schema/tasks.schema.json` adds the property. D001's body (standard and full) ends with "Approved by WHO on DATE." `registry` validation warns `PLAN.md changed since it was approved` when the hashes differ. Rejected:
- storing the approval in the registry, which isn't per plan;
- refusing on a hash mismatch, which would block a whole workstream over a typo fix.

### D-OPEN: `ws-open` block and `awaits`
`split_blocks` accepts `ws-open`. Its lines are `Q1: question`. At seed:
1. Each question becomes an open decision (`who` = `planner`), numbered after D001.
2. `awaits` in each task's JSON is rewritten from `Q` to `D` ids.
3. `needsUserDecision` is set true wherever `awaits` is non-empty.

Seed refuses the R3 cases. `awaits` joins `TASK_FIELD_DEFAULTS` (`[]`) and the schema. `validate_tasks` warns, on open tasks only, about a bare `needsUserDecision` with nothing in `awaits`, and errors when `awaits` names a decision the log doesn't have. Rejected: retyping `needsUserDecision` (T1).

### D-RELEASE: `ws decide --closes` releases waiting tasks
After closing, `tasks.release_awaiting(queue, still_open_ids)` clears `needsUserDecision` on every open task whose `awaits` are all closed. It returns those ids, which `cmd_decide` prints. `act.commit_decision` takes the queue path too: it commits both files and restores both on failure (T5). `why_not_actionable` says `awaits D003` instead of `needsUserDecision` when it can, and `ws show` prints it. Tested beside the existing decide tests in `tests/test_act.py` and `tests/test_decisions.py`.

### D-TEXT: protocol, template and skill
- `PROTOCOL.md` plan-shape gains a Requirements section and the `ws-open` block. task-schema gains `awaits`, and stop rule 9 points to it.
- `templates/PLAN.md` gains `## 2. Requirements` (later sections renumber). `PLAN.lite.md` gets an optional line.
- `ws-plan` changes three steps:
  - step 2 writes requirements and turns anything unanswered into `ws-open`;
  - step 4 has every task cite the requirements it serves;
  - step 6 passes `--approved-by` with the name the user gave, else `user`.
- `ws-coordinate`'s "a task the plan didn't foresee" line stays.

`make audit` must stay within budget. The planner is at 1376 of 3000 now.

### D-EVAL: a `plan` scenario
`Scenario("plan", ..., check_plan, worker=False)` uses the normal sample repo. Its prompt asks for a small new workstream (`notes`, prefix `N`), adding two files under `docs/`. It gives the scope answers and says the user, `pat`, approves and wants it created. `check_plan` requires:
- `notes` is registered;
- `PLAN.md` has at least one `R`, and every `R` is cited;
- `plan.approvedBy` is `pat`;
- every task is `todo`;
- nothing outside `workstreams/` and the registry changed;
- `ws validate` passes.

Stub behaviours: `plan-good`, plus `plan-starts`, which claims a task and must fail. Rejected: checking the plan's wording, which judges prose.

## 5. Tasks

| Id | Title | Blocked by |
|---|---|---|
| PQ-01 | Requirement ids and reverse coverage at seed | |
| PQ-02 | Record approval and warn on an edited plan | PQ-01 |
| PQ-03 | Open questions as open decisions, `awaits` | PQ-02 |
| PQ-04 | `ws decide --closes` releases waiting tasks | PQ-03 |
| PQ-05 | Protocol, template and ws-plan text (foreground) | PQ-04 |
| PQ-06 | A `plan` eval scenario with stub behaviours | PQ-05 |
| PQ-07 | End-to-end proof and Claude Code evals (foreground) | PQ-06 |

PQ-01 to PQ-04 share `plan.py`, `cli.py`, `tasks.py` and the test fixtures, so they run as a chain. PQ-05 and PQ-07 touch `.claude/` and run in the foreground.

## 6. End-to-end verification

PQ-07 runs the real CLI in a scratch repo. Using `--root`, it seeds plans that each hit one refusal and quotes each refusal:
- no `R`;
- an uncited `R`;
- no `--approved-by`;
- an unawaited `Q`;
- a bare `needsUserDecision`.

It then seeds a good plan with one open question. It shows the awaiting task held out of `ws wave`, closes the decision with `ws decide --closes --commit`, and shows the task offered. It edits `PLAN.md` and quotes the validate warning. It confirms `ws validate` over this repo has no new warnings for the closed workstreams. Finally it runs `make eval AGENT=claude-code`, all scenarios including `plan`, on Opus 5.5 at medium effort. That costs about $3.50, and the cost is recorded in `docs/decisions/0021-plan-quality.md`, which also marks gaps 2, 3, 6 and 9 closed in `docs/spec-driven-gaps.md`.
