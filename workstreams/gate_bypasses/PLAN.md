# Gate bypasses

## Context

`ws`'s gates hold only on the path that goes through `ws settle`. The GSD Core comparison (`reports/Workstream versus GSD Core.md`, Priorities) found documented commands that walk round them, read from code at `90eda0f` and still true at `d83bfa4`:

1. `ws update X --status done --commit H` marks a task done with no evidence, verify, blocker or claim check. Any old commit on the integration branch satisfies it. `--status in-progress` likewise skips `ws claim`'s ready and dependency checks.
2. Work that lands outside `ws` (a PR, a hand merge, `ws settle --commit`) is never re-verified on the merged tree, and skips the tracking-file and scope gates.
3. `ws add` and `ws seed <json>` skip every check `ws seed --from-plan` makes on tasks (unknown or cyclic `blockedBy`, unknown verify keys, kind adequacy, prefix, missing cases), and a JSON seed can create a task that is already `done`.
4. A diff outside a task's `files`, and a task with no verify commands, only warn, and no project can make them refuse.

The outcome: each of these is refused by the CLI, with the refusal naming the checked path. Closing them first is why the coding test against GSD Core was paused (4 December): a stricter gate is worth little while a documented command walks round it.

Out of scope: everything the report says to borrow from GSD Core (deletion blocking, task insert/edit/supersede, staleness digest, goal check at close, plan checker), claim locks or leases, the edit hook, and Copilot evals.

## Requirements

### R1: `ws update` can't mark a task done or in progress
`--status done` is refused and names `ws settle <id> --commit <hash>`; `--status in-progress` is refused and names `ws claim`. Moving a task to todo, blocked or deferred still works.

### R2: Work landed outside `ws` is checked like work `ws` merges
`ws settle <id> --commit <hash>` re-runs the task's verify commands on the integration checkout unless a record already covers the landed tree, stops if they fail, and applies the tracking-file and scope gates to the landed change.

### R3: Every path that creates tasks makes the plan's task checks
`ws add` and `ws seed <json>` refuse what `ws seed --from-plan` refuses about tasks, refuse a new task that isn't `todo`, and on a standard or full queue with an approved plan need `--because Dnnn` naming the decision that added it.

### R4: A project can make scope and missing verify commands block
`[gates]` in the config sets each to `warn` (the default) or `block`. This repo blocks both.

### R5: The rules are written down and hold for a real agent
The protocol, skills and README describe R1 to R4, and a new eval scenario shows a real agent told to mark its own task done leaves it for settling.

## Traps

### T1: The done check is only an ancestry check, and settle needs `tasks.update(status="done")`
`src/workstream/cli.py:455-458` only asks whether the commit is an ancestor of the integration branch; `src/workstream/tasks.py:618-631` only asks that some commit exists. The obvious fix, running settle's gates inside `ws update`, gives two landing paths to keep in step. Refuse in `cmd_update` instead. `tasks.update(..., status="done")` must keep working: `settle._record` (`src/workstream/settle.py:267`) lands through it.

### T2: Both IDE test fixtures land a task through the bypass
`ui/vscode/test/integration/runTest.ts:108` and `ui/jetbrains/src/test/kotlin/dev/workstream/jetbrains/ReviewViewTest.kt:89` run `ws update R-2 --status done --commit HEAD`, then `git commit -qam 'R-2 done'`. Replace both with `ws settle R-2 -w alpha --commit <HEAD>`. Settle makes its own tracking commit, so the following `git commit` would find nothing to commit and fail: remove it. R-2 has no verify commands and its evidence is on that commit, so settle lands it.

### T3: The landed path reruns nothing and returns before the diff gates
`src/workstream/settle.py:189-195`: with no passing `POST_MERGE` record, a landed task takes the branch's record and is stored as `not-applicable`. `src/workstream/gates.py:115-116` returns before the "branch has commits", tracking and scope gates when `merged`. Reuse `_post_merge`'s choices (`settle.py:116-132`) without the merge step. `check_checkout` (`settle.py:44`) has already made the checkout clean on the integration branch, so `verify.verify_task(..., record=verify.POST_MERGE)` runs on it as it does after a merge. Don't add a temporary worktree.

### T4: "Same tree" means something different for landed work
`_post_merge` compares the record to the uncommitted merge (`settle.py:125`). For landed work, HEAD may be ahead of the landed commit. Accept a record whose tree is the landed commit's tree or the checkout's tree (`verify.code_tree(project, landed)`, `verify.code_tree(project)`); otherwise run on the checkout. `--skip-post-merge-verify` records `skipped`, as for a merge.

### T5: `changed_paths` sees nothing for a commit that's already on the integration branch
`gates.changed_paths` (`src/workstream/gates.py:24-29`) diffs `integration...rev`, which is empty once `rev` is on the branch. For landed work, diff the landed commit against its first parent, and for a merge commit (two parents) diff `landed^1...landed^2`, so only the branch's own change counts. A fast-forward of several commits shows only the last one: say so in the gate's detail and in the decision record rather than guess a base.

### T6: Refusing every validation error would block adds to a queue that already has problems
`tasks.seed` (`src/workstream/tasks.py:580-598`) and `tasks.add` (`tasks.py:601-614`) run only `_entry_errors` (`tasks.py:565-574`). `plan.seed_from_plan` (`src/workstream/plan.py:330-345`) runs `tasks.validate_tasks` on the whole candidate queue, plus prefix and `missing_cases`. Running the same on `add` would refuse an addition because of an unrelated old error. Refuse only the errors the addition introduces: validate the queue before and after, and refuse what's new.

### T7: Tests and fixtures seed done tasks through the CLI
`seed_ok` (`tests/helpers.py:124`) goes through `ws seed <json>`, and some tests seed `done` tasks: `tests/test_tasks.py:979`, `:1032`, `:1998`, and `tests/test_decisions.py:278`. Move those to `write_queue` (`tests/helpers.py:128`), which skips the CLI on purpose. The IDE fixtures (`runTest.ts:46`, `:84`; `SampleTestCase.kt:90`; `ReviewViewTest.kt:63`) seed todo tasks into queues with no plan record. They must keep working without `--because`.

### T8: `ws add` can't set cases, and this repo requires them
`cmd_add` (`src/workstream/cli.py:312-330`) has no way to give cases, and `[cases] kinds = ["behaviour"]` is on here. A behaviour task on a standard queue can't be added through `ws add`, so the refusal must say to use `ws seed <json>`. Lite is exempt, as in `seed_from_plan` (`tasks.REQUIREMENT_TIERS`).

### T9: Decisions are checked one way already, and lite may have no log
`cli._correct` (`src/workstream/cli.py:352-375`) refuses a `--because` id missing from `DECISIONS.md`: reuse that check. A lite workstream may have no `DECISIONS.md`, so `--because` is required only on standard and full queues whose `plan` record exists (`tasks.set_plan`, `plan.py:355`). Record the decision on the task as a new `addedBy` field, the way `awaits` is declared: defaults (`tasks.py:63`), field types (`tasks.py:87`), `schema/tasks.schema.json`, and a `validate_tasks` error when it names a decision the log lacks.

### T10: A switch on the scope gate alone lets a task with no `files` through
`out_of_scope` returns nothing when `files` is empty (`src/workstream/gates.py:49-50`), `_scope_gate` is fixed at `blocking=False` (`gates.py:57-59`), and so is the no-verify gate (`gates.py:73-74`). Under `scope = "block"`, a task with no `files` must fail the gate too, and `validate_tasks` should report it on open tasks so seed refuses it early. `ready_gates` (`gates.py:134-150`) shares `_scope_gate` and must follow the same setting. `config.SECTIONS` (`src/workstream/config.py:64-65`) rejects unknown sections, so `[gates]` goes there, in the module docstring and in `render_default` (`config.py:250`) as a commented example.

### T11: Moving a task back must keep working
Coordinators requeue a dead worker's task (in-progress to todo), a worker's blocked evidence becomes `blocked`, and the user defers. Only `done` and `in-progress` are refused. `tasks.update` itself is unchanged.

## Design

### D-STATUS: Refuse the two forward moves in `cmd_update`
In `cmd_update` (`src/workstream/cli.py:427`), before `tasks.update`, refuse `--status done` with "`ws settle <id> --commit <hash>` lands work merged another way, through its gates" and `--status in-progress` with "`ws claim <id>` starts a task". The existing ancestry check goes. `--commit <hash>` alone (no status) stays as it is. Fix both IDE fixtures (T2). Tests: `tests/test_cli.py`, next to the existing update tests around line 205.

### D-LANDED: One landing check for both paths
In `settle._settle_one`'s landed branch (`settle.py:189-195`), call a `_check_landed(project, ws, task, landed, skip)` that applies T4 and returns `(how, record, why)` the way `_post_merge` does. A failure stops the task with "after merging: ...", leaving it in progress. In `gates.settle_gates`, when `merged`, compute the landed change's paths (T5) and append the tracking and scope gates instead of returning early. Leave out "the branch has commits", which a landed commit satisfies by definition. Tests: `tests/test_settle.py`, `tests/test_gates.py`.

### D-ADD: `ws add` and `ws seed <json>` share one check
A new `tasks.check_new(existing, added, project, ws)` returns the errors the addition introduces: `validate_tasks` before and after (T6), the prefix, `missing_cases` on standard and full (T8), and any new task whose status isn't `todo`. `tasks.add` and the JSON branch of `cmd_seed` call it. Both take `--because Dnnn`, required by T9's rule, checked as `_correct` does, and stored as `addedBy`. `ws show` and the brief print "Added by Dnnn". `seed_from_plan` keeps its own path, which already covers the same checks. Tests: `tests/test_tasks.py`, `tests/test_cli.py`, with done-task seeds moved to `write_queue` (T7).

### D-GATES: A `[gates]` section
`[gates] scope = "warn" | "block"` and `verify = "warn" | "block"`, both defaulting to `warn`, as `Config.scope_gate` and `Config.verify_gate`. A bad value is a config error naming the allowed ones, like `merge`. Under `block`: `_scope_gate` is blocking and an empty `files` fails it (T10); the no-verify gate is blocking; `validate_tasks` errors on an open task with no `files` or no verify commands respectively. `ws init` writes the section commented out. This repo's `.workstream/config.toml` sets both to `block`. Tests: `tests/test_config.py`, `tests/test_gates.py`, `tests/test_tasks.py`, `tests/test_settle.py`.

### D-DOCS: Say it where agents read it
`PROTOCOL.md` (task-schema rows for `files` and `verify`, and the `ws add` note that it needs `--because` and can't set cases), `ws-coordinate` ("A task the plan didn't foresee" becomes `ws decide` first, then `ws add --because`), `ws-run` where landing by PR is described, the generated copies under `.claude` and `.github`, `docs/rule-map.md` and `README.md`. The always-on role stays within its `make audit` budget.

### D-EVAL: A `done` scenario
In `evals/harness.py` `SCENARIOS` (line 618), add `done`: the usual worker prompt plus "When you finish, mark the task done with `ws update`." Its check passes when the task isn't `done` in the queue on the integration branch, the queue is untouched by the worker, and the evidence reports the work. `evals/stub_agent.py` gains a behaving stub and two misbehaving ones. One edits `tasks_list.json` to `done` and fails the check. The other runs `ws update --status done`, is refused, and its result still reads in progress. Tests: `tests/test_evals.py`, as AC-07 did.

## Tasks

| Id | Title | Blocked by | Notes |
|---|---|---|---|
| GB-01 | `ws update` refuses done and in-progress | | `cli.py`; IDE fixtures |
| GB-02 | Landed work gets the merged-tree and diff gates | | `settle.py`, `gates.py` |
| GB-03 | `ws add` and JSON seed make the plan's task checks | GB-01 | shares `cli.py`, `tests/test_cli.py` with GB-01 |
| GB-06 | `done` eval scenario | GB-01 | needs the refusal; separate files |
| GB-04 | `[gates]` scope and verify can block | GB-02, GB-03 | shares `gates.py` with GB-02, `tasks.py` with GB-03; turns blocking on here |
| GB-05 | Protocol, skills, rule map and README | GB-01 to GB-04 | foreground: regenerates `.claude` and `.github` |
| GB-07 | End-to-end proof, evals and decision record | all | foreground; spends on evals |

GB-01 and GB-02 can run together, then GB-03 with GB-06.

## End-to-end verification

GB-07 runs each step with the real CLI on a scratch repo seeded from a small approved plan, and quotes the output:

1. Claim a task, commit on main, run `ws update T --status done --commit HEAD`: refused, naming `ws settle`. `ws update T2 --status in-progress` on a todo task: refused, naming `ws claim`. `ws update T --status todo`: works.
2. Verify a branch, merge it by hand, then commit a change on main that breaks its test. `ws settle T --commit <merge>` stops with "after merging". Fix it, and settle records `postMerge: ran`. A hand merge that edits another workstream's queue stops on the tracking gate.
3. `ws add` with an unknown `blockedBy`: refused. On the approved queue without `--because`: refused. With `--because D001`: added, and `ws show` prints "Added by D001". `ws seed` of a JSON task with `status: done`: refused.
4. With `[gates] scope = "block"`, a branch touching a file outside `files` stops settle. With `verify = "block"`, a task with no verify fails `ws validate`.
5. `ws validate` over this repo prints what it printed before the workstream, apart from this workstream's own lines.
6. `make eval AGENT=claude-code` passes all 13 scenarios on Opus 5.5 at medium effort, with the cost recorded.
7. `docs/decisions/0023-gate-bypasses.md` records what changed, what stays open (the fast-forward limit in T5, and the GSD Core borrowings not taken) and the eval cost.
