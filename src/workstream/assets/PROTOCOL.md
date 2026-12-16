# Workstream protocol

Version 1. `ws protocol <section>` prints one section, so nobody loads the rest. A rule the CLI can enforce isn't here: the CLI refuses instead.

## worker

- Do this task only, then stop. Other work you find goes under Gotchas.
- Ending your turn ends you: nobody resumes you, and whatever you left running dies with you. Don't end it until you have reported.
- Search before you read, then read only the lines you need. Whatever you read stays in your context for every later call.
- Write code, docs and your own evidence file. Every other file in a workstream folder, and the registry, belongs to the coordinator.
- A change to a file you can't edit goes last in your evidence, under `## Text to apply`: a line of ### `path`, then the exact text.
- Check each acceptance item for real and quote what you saw. "Done" isn't proof.
- A task with cases: write a test for each case and link it under its item, as `- C1 -> <test id>`. All of a case's tests must pass. Under `[cases] tests`, each linked test must also fail on the base with only the branch's test files laid on top, unless its case holds: then it must pass there. Don't change or drop a case: propose that instead. Only exit codes are judged, so a skipped test passes and a test can be weaker than its case: make each one fail when its case doesn't hold.
- A result that differs from an acceptance item goes under Proposed decisions as well as in the proof, even if you think it's fine.
- Findings in the baseline aren't yours: don't fix them, and don't add to them.
- A reversible call goes in your evidence as `### P1: the call`, with the reason and what you rejected. Never invent a `D` number. End one that someone must still settle with `**Open.**`.
- Don't reopen a recorded decision without new evidence.
- Stop rather than guess when `ws verify` can't pass, the work needs something out of scope, it would contradict a decision, the plan missed something that changes the design, the task's premise is wrong, or a `verify` command can't prove what acceptance claims. Write `- **Status:** blocked (the reason)`, commit that, and report.
- Don't merge, and don't switch to the integration branch. The one exception is the landing step a foreground brief gives, which names the integration checkout and switches nothing.

## files

| File | What it is | Who writes it |
|---|---|---|
| `PLAN.md` | The design. Immutable once approved | Planner, once |
| `tasks_list.json` | The queue | The CLI only |
| `baseline.json` | What commands reported before work began | `ws baseline record` |
| `DECISIONS.md` | Settled calls. Not reopened without new evidence | `ws settle` for workers' proposals; `ws decide` for anyone else's |
| `PROGRESS.md` | History, newest first | `ws settle` |
| `session_handoff.md` | Where things stand now, overwritten each time | `ws settle`, `ws handoff` |
| `evidence/<TASK>.md` | What one task did and proved | That task's worker, on its branch |
| `epics/epics.json` | The project's epics and features, with stored status | The CLI's `epic` commands; only `ws close` marks a feature done |
| `epics/<epic>/EPIC.md`, `<feature>.md` | Specs, with `### RULEn:` rules | Anyone, on the integration branch; never a task branch |

Each fact has one home; elsewhere, cite it. Before writing a sentence, ask whether the code, the diff or a reference already says it.

## plan-shape

An approved plan is one Markdown file with these sections, then the blocks below. `ws seed --from-plan` splits it, so nothing is written twice.

1. **Context:** why, the outcome, and what is out of scope.
2. **Requirements:** `### R1: <one line>`, each an outcome the user can check. Required except on `lite`.
3. **Traps:** `### T1: <one line>`, with `file:line`, what makes the obvious change wrong, and what to do instead.
4. **Design:** `### D-<NAME>: <one line>`, naming files, functions and rejected alternatives, and how it is tested.
5. **Tasks:** a table of id, title and blocked-by, noting which share files or run in the foreground.
6. **End-to-end verification:** how the last task proves the outcome for real.

Tasks cite requirements, traps and designs in `findings`, and `ws brief` gives each worker only those sections. Seed refuses a requirement no task cites; an uncited trap or design warns. Except on `lite`, it also refuses a task of a kind in `[cases]` that states no case. `ws seed --from-plan` needs `--approved-by WHO`.

````
```json ws-tasks
{"scope": {"inScope": [], "outOfScope": [], "rule": "one binding sentence"}, "tasks": [...]}
```

```text ws-decisions
What the user chose or ruled out.
```

```text ws-open
Q1: a question only the user can settle
```
````

Each `Qn:` line becomes an open decision, and seed refuses one that no task names in `awaits`.

## map-shape

A decide map's plan is one Markdown file with these sections, then the blocks `ws protocol plan-shape` shows. It needs no requirements, and `ws seed --from-plan` refuses it without a Destination.

1. **Destination:** where the map leads: the decision or spec it ends in, and which of ws-epic, ws-feature or ws-plan it hands off to.
2. **Notes:** what is already known, with sources and `file:line`, so no ticket redoes it.
3. **Not yet specified:** the fog, one `### F1: <one line>` patch each: what isn't known well enough to ticket yet.
4. **Out of scope:** what the map deliberately does not decide.
5. **Tickets:** a table of id, type, title and blocked-by.

A ticket is a task whose `kind` is its type. It has no `verify`: it lands only on a decision its evidence proposes.

| Type | Resolved by | Driven |
|---|---|---|
| `research` | reading sources outside the repo and quoting them | AFK: a background worker |
| `prototype` | building something small under its `files`, with the user | HITL: `requires` lists `user`, so it runs in the foreground |
| `grilling` | asking the user in rounds, never answering for them | HITL: `requires` lists `user` |
| `task` | doing the work, or giving the user a checklist | Either: its `requires` chooses |

**Fog or ticket:** can the question be stated precisely now? If so, it is a ticket; if not, it stays fog.

`PLAN.md` is immutable, so fog is never crossed out. Graduating a patch into a ticket, or ruling a ticket or a patch out of scope, is a decision naming it, recorded with `ws decide`. A graduated ticket follows with `ws add --because <Dnnn>` and cites the patch in `findings`, so its brief carries it; a ticket ruled out goes `ws update <ticket> --status deferred`.

## task-schema

Required: `id` (`<PREFIX>-01`), `phase`, `priority` (10, 20, 30; the real order), `title`.

| Field | Holds |
|---|---|
| `kind` | What it produces; `[adequacy]` in the config says what that kind must verify with |
| `summary` | What the task requires |
| `findings` | Plan sections to read: `T1`, `D-API` |
| `files` | Expected paths, folders or globs. Touching anything not here or in `docs` warns; under `[gates] scope = "block"` it stops settle, and an open task with no `files` is invalid. `ws update <task> --files <path> --because <Dnnn>` adds to an open task's list |
| `docs` | Paths that bear on the task; each must exist, and may be changed |
| `acceptance` | Observable facts: a named test, a command and its output. `{"text": "...", "kind": "manual"}` for a person's check. `{"text": "...", "expect": "72/5/16"}` fails `ws verify` unless that literal is in the logs of its commands. A name filter that matches nothing can still exit 0, so there `expect` should name the line the runner prints for that test passing: a bare test name can match an echoed command. `ws add --acceptance` can't set `expect`, and `ws seed` can add such a task to an existing queue. `ws update <task> --acceptance <n> "<text>" --expect "<literal>" --because <Dnnn>` sets it on a corrected item; without `--expect` the old literal goes |
| `cases` | On an acceptance item that isn't `manual`, where the project has a `[cases]` command: `{"text": "...", "cases": [{"id": "C1", "case": "situation, then expected outcome"}]}`, with `"holds": true` on a case for behaviour that must stay as it is. Ids are unique in the task, which needs a `verify`. Each case needs a linked test (`- C1 -> <test id>` in the evidence; no spaces in an id) that exits 0 when `ws verify` runs it. The runner must not exit 0 for a test that doesn't exist. Where `[cases] tests` globs the test files, the base run also runs each linked test on the merge base with the integration branch, with only the branch's test files laid on top: it must fail there, or pass for a case that holds. A test from a file outside `[cases] tests` isn't laid on top. What this can't catch: a skipped test exits 0, and a test can be weaker than its case. `ws add` can't set cases. `ws update <task> --case C1 "<text>" --because <Dnnn>` corrects one |
| `verify` | Keys from `[commands]`, or a raw command. Must run what the task produces. None warns at settle; under `[gates] verify = "block"` it stops settle, and an open task with none is invalid |
| `blockedBy` | Task ids. Tasks sharing files must be chained |
| `awaits` | Open decisions it waits on; in a plan, `Q` ids from `ws-open`. a decision made with `--closes` releases it |
| `needsUserDecision` | True only for what planning couldn't settle; seed sets it for a task with `awaits` |
| `mode` | `background`, or `foreground` for a task needing a session to itself. Both get a worktree |
| `requires` | The config's values, such as `browser` or `user`; some force foreground |
| `releaseImpact` | `none`, `patch`, `minor` or `major`, required on a `full` workstream |
| `notes` | Hints. Nothing branches on free text |

`ws add` and `ws seed <json>` make the same checks as seeding a plan, and a new task must be todo. On an approved standard or full queue each needs `--because <Dnnn>`, a decision already logged. `ws add` can't set cases or `expect`; `ws seed <json>` can. `ws update` sets a status only to todo, blocked or deferred: `ws claim` starts a task and `ws settle` lands one.

## standards

The standards axis of a review, run apart from the spec axis.

Sources: the paths in `[review] standards`. With none, find them: the agent instruction files (AGENTS.md and the like), CONTRIBUTING.md, CODING_STANDARDS.md, and docs on standards. Name what you used, or that you found none.

Two rules bind every finding:

1. A documented standard overrides the baseline below. Where the repo asks for what a smell warns against, the repo wins.
2. Each smell is a judgement call, not a violation: report it only where it costs something in this diff. Skip what tooling enforces (formatters, linters, type checkers): it isn't yours to report.

The baseline, adapted from Martin Fowler's *Refactoring* (2nd ed.), each as what it is -> how to fix it:

- **Mysterious Name:** a name that doesn't say what the thing does -> rename it; if no good name comes, rethink the design.
- **Duplicated Code:** the same logic in more than one place -> extract it to one function and call that.
- **Feature Envy:** a function that uses another module's data more than its own -> move it to where the data lives.
- **Data Clumps:** the same values passed around together -> make them one object.
- **Primitive Obsession:** strings and numbers standing in for domain ideas -> give the idea its own type.
- **Repeated Switches:** the same switch on a type in several places -> one dispatch, by polymorphism or a table.
- **Shotgun Surgery:** one change means edits in many places -> gather what changes together into one module.
- **Divergent Change:** one module changed for unrelated reasons -> split it, one reason each.
- **Speculative Generality:** hooks, parameters or abstractions nothing uses yet -> remove them.
- **Message Chains:** `a.b().c().d()` reaching through objects -> hide the walk behind one call.
- **Middle Man:** a class that only delegates -> call the real object directly.
- **Refused Bequest:** a subclass that ignores or undoes what it inherits -> use delegation instead of inheritance.

Report, under a standards heading of its own: hard violations first, each citing its source and the rule it breaks, with `file:line`; then smells, each labelled "possible <smell>" and quoting the hunk. Don't merge or rerank them with the spec findings.

## stop

Stop, say exactly what fired and what is left, and ask. Never guess past one. Files hold all the state, so running again resumes.

1. `ws validate` or `ws reconcile` reports a problem you didn't cause. Report it; don't repair past it.
2. A task comes back blocked: pass on the reason word for word, as a decision the user owes.
3. A worker asks a question or stalls. Pass it on unanswered.
4. `ws settle` doesn't land a task: failed gates, a conflict, or checks failing after the merge. Don't resolve conflicts by hand.
5. `ws wave` exits 3: open tasks remain and none can start.
6. A round lands nothing, whatever the workers said.
7. A workstream it depends on isn't done, or the queue closes with deferred tasks.
8. A release would be `major`, or its checks go red.
9. An open decision has tasks waiting on it (their `awaits`): it goes to the user before those tasks are claimed.
10. `ws settle` says a brief is over budget. The merge stands; what to do about the brief is the user's call.
