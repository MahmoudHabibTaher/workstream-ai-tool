# Acceptance cases: plan

## 1. Context

Gap 4 in `docs/spec-driven-gaps.md`: most acceptance is judged by reading prose. `ws` proves that a task's commands passed on the code that lands. It can't tie a passing command to an acceptance item, so the worker's pasted output does that. Of 539 items across this repo's 148 tasks, 7 use `expect`, 16 are `manual` and 516 only need something written after `->`.

The gaps doc suggested requiring each quote to appear in a `ws verify` log. That would refuse most honest evidence, because workers quote narrow test runs, scripts and files that no verify command prints. Instead, test cases are decided while planning and approved with the plan. The worker writes a test for each case and links it, and `ws verify` runs the linked tests.

**Outcome:** a behaviour task can't be seeded from a plan without test cases, and can't land unless every case has a linked test that `ws` itself ran and saw pass on the code that lands.

**Out of scope:**
- Red-before-green runs, mutation testing, and any judgement of whether a test matches its case. That stays with `ws-review`.
- Reading test output or JUnit reports for cases. Only exit codes count.
- Recording a person's confirmation of `manual` items, and any change to `expect` or plain items.
- More than one case command per project. A project with several runners points it at a script.
- Rerunning cases after close (gap 8), amending `PLAN.md` (gap 5), UI changes, Copilot evals, rewriting closed workstreams.

**Public tools, read on 2026-12-02.** None fits well enough to adopt:
- [IIKit](https://github.com/intent-integrity-chain/kit) is closest: Gherkin from the spec before code, `@TS-001` tags, hash-locked steps, step coverage, red-then-green runs. It brings its own workflow and step definitions.
- [swingerman/atdd](https://github.com/swingerman/atdd): Gherkin before the plan, generated tests, exit-code gates, mutation testing. Also a whole workflow.
- [OpenSpec](https://github.com/Fission-AI/OpenSpec/blob/main/docs/commands.md): WHEN/THEN scenarios. Its verify step is an agent looking for evidence, and doesn't block.
- [Kiro](https://kiro.dev/docs/specs/correctness/): properties linked to requirements and tasks, tied to its IDE.
- [Spec Kit](https://github.com/github/spec-kit): its page doesn't say how scenarios link to tests. [A template mirror](https://www.mintlify.com/github/spec-kit/advanced/templates) shows Given/When/Then.
- [StrictDoc](https://strictdoc.readthedocs.io/en/latest/traceability_matrix.html) and OpenFastTrace trace requirements to source. OpenFastTrace's guide didn't load, so it is unassessed.

Borrowed: stable case ids, and cases fixed at approval that only a recorded decision changes. Not borrowed: Gherkin, any dependency (0001 keeps the core stdlib-only).

## 2. Requirements

### R1: a behaviour task states its test cases in the approved plan
Where a project configures `[cases]`, seeding a standard or full plan refuses a task of a listed kind with no case. A project that configures nothing sees no change.

### R2: every case has a linked test that ws ran and saw pass
`ws verify` runs each linked test and judges it by exit code alone. `ws settle` refuses a case that is unlinked, not run, failed, or relinked since the run.

### R3: a runner that exits 0 when no test matches counts as a failure
`ws verify` first asks the runner for a test that can't exist. Exit 0 there fails every case.

### R4: approved cases change only through a recorded decision
A worker can't drop or reword a case. `ws update` corrects or adds one, naming the decision.

### R5: planners, workers and reviewers are told, and real agents follow
The protocol, templates and skills describe R1 to R4 within their context budgets, and Claude Code evals show a planner writing cases and a worker linking them.

### R6: nothing that exists breaks
Existing queues and closed workstreams validate with nothing new to say. The UIs keep reading acceptance as strings.

## 3. Traps

### T1: evidence is not part of the code hash
`verify.code_tree` (`src/workstream/verify.py:47`) removes every tracking folder, evidence included. A worker could verify, then point a case at another test, and the record would still match. The record has to keep each case's links, and the gate has to compare them with the evidence at the revision that lands.

### T2: workers are told to verify before they write evidence
`brief._finish_lines` (`src/workstream/brief.py:204`) puts `ws verify` first and `ws evidence new` second. Links live in the evidence, so for a task with cases the order has to swap. `tests/test_brief.py` pins the step text at lines 344, 358, 402 and 416, so a task without cases must keep it exactly.

### T3: case text can hold an arrow
`ARROW_RE` (`src/workstream/evidence.py:40`) takes the first `->` on a line, and a case such as "close D002 -> still held" contains one. The link line holds only the id and the test, never the case text.

### T4: log names collide for long test ids
`verify._log_name` (`:132`) cuts a label at 40 characters and adds a hash only to raw commands. Two tests of one class share their first 40 characters, so one log would overwrite the other. Case logs always carry the hash.

### T5: a test id goes into a shell command written by the project
`run_command` (`verify.py:79`) uses `shell=True`, and a make variable is expanded again, so quoting alone isn't enough. Accept only a strict character set that can't start with `-`, and quote it as well. Ids with spaces aren't supported; say so.

### T6: a task with no verify commands skips the gates
`gates.verification_gates` (`src/workstream/gates.py`) returns early with no labels, and `settle._post_merge` calls such a task `not-applicable`. Cases on such a task would never be checked. Refuse it in validation, as `_expect_errors` (`tasks.py:279`) already does for `expect`.

### T7: a partial verify must not drop or fake case results
`verify_task` keeps earlier results for a `--key` subset only when the tree is unchanged. Case results follow the same rule and also need unchanged links. The case runs come before the second `code_tree` read, so a test that edits sources is caught.

### T8: left_open D002 rejected detecting "no tests ran"
It rejected reading the exit code, which "says nothing", and matching runner output, which `tests/test_no_project_literals.py` keeps out of core. The probe is new evidence, not a reversal: it asks the runner what it exits with for a missing test, so the exit code then says something. Core still names no runner. The docs state what it can't catch: a skipped test exits 0 too.

### T9: correcting an item rewrites it by position
`tasks.correct_acceptance` (`tasks.py:602`) replaces `text` and drops `expect`, because the old literal belonged to the old text. Evidence pairs by item number. Cases have ids of their own, unique in the task, and stay put when the item's text is corrected; a case is corrected by its id.

### T10: schemas are closed, and UIs read strings
`schema/tasks.schema.json` sets `additionalProperties: false` on acceptance items and on `verification`, and `tests/test_schema.py` holds the code to it. `snapshot._for_display` sends `acceptanceText` as a list of strings that the UIs draw. Keep that type: `acceptance_text` only gains a short suffix. Queue `schemaVersion` stays 3, as it did for `awaits`.

### T11: validate runs over every workstream
Warnings for missing cases apply to open tasks only, like the other open-only rules in `tasks.validate_tasks`, so closed queues gain none.

### T12: always-on context is at 149 of 150
`make audit` on both adapters. Skill descriptions and the pointer can't grow; text goes in protocol sections and skill bodies.

## 4. Design

### D-CONFIG: a `[cases]` section
```toml
[cases]
command = "make test TESTS={test}"
kinds = ["behaviour"]
```
In `config.py`: `case_command: str = ""`, `case_kinds: tuple[str, ...] = ()`. Refuse a command without `{test}` and `kinds` without a command. `render_default` writes a commented example. Rejected: a test key in `[commands]`, which must run as it stands. Tested in `tests/test_config.py`.

### D-MODEL: cases on an acceptance item
`{"text": "...", "cases": [{"id": "C1", "case": "situation, then expected outcome"}]}`. Ids match `C\d+` and are unique within the task. Errors: a duplicate or bad id, empty case text, cases on a `manual` item, an empty `cases` list, cases with no `verify`, and, on open tasks, cases where the project has no `[cases]` command. `tasks.cases(task)` lists them in order. `acceptance_text` adds ` (cases C1, C2)`; `ws show` and the brief print each case under its item. Rejected: a new item `kind`, since having cases already says it. Tested in `tests/test_tasks.py` and `tests/test_schema.py`.

### D-SEED: seed refuses, validate warns
`tasks.missing_cases(task, config)` is true for a task whose kind is in `case_kinds` and which has no case. `seed_from_plan` refuses it on `REQUIREMENT_TIERS`; `validate_tasks` warns for open tasks on those tiers, which also covers `ws add` and a JSON seed. Lite is exempt. Rejected: refusing in `ws add`, which can't set cases. Tested in `tests/test_plan_tools.py`.

### D-LINK: the worker links tests in its evidence
Under the item, one line per test: `- C1 -> tests.test_x.Class.test_y`, optionally in backticks. A case may have several lines, and all of its tests must pass. The skeleton writes `- C1 ->` and a double-brace placeholder per case, which the existing placeholder check refuses until filled. `evidence.parse` gains `links: {case id: [test ids]}`. `problems` reports a case with no link, a link to an unknown case, and an id outside the safe set (T5). An item with cases needs no quote. For a task with cases, the brief's finish steps put the links before `ws verify`, and then point to `ws evidence check` as now. Rejected: ids in test names or source tags, which need a parser per language. Tested in `tests/test_brief.py` and a new `tests/test_evidence.py`.

### D-RUN: verify runs the probe, then each linked test
In `verify_task`, after the commands: read the links from the evidence in the working tree. If any exist, run the probe, the command with the first linked id plus `_ws_no_such_test`. Exit 0 fails every case: "the [cases] command exits 0 for a test that doesn't exist". Then run each distinct test once, pass on exit 0 only, with no baseline. The run record gains `cases: [{id, tests: [{test, exit, log}], verdict, reason}]`. A case with no link is a fail: "no test linked". Output has one line when all pass (`PASS cases 3/3`), and a capped tail per failure. A `--key` subset follows T7. Rejected: a batch run of all ids, where one exit code can't be told apart. Tested in `tests/test_verify.py` with commands that echo, as `ExpectTests` does.

### D-GATE: settle and evidence check compare
`verification_gates` takes the evidence text. A new blocking gate, "every acceptance case has a passing test", fails when the record lacks a case the task has now, a case failed, or its links differ from the evidence (T1). Post-merge runs go through `verify_task`, so merged code runs the cases too. `verify.summary` keeps `cases: [{id, tests, verdict}]` in the queue, because settling deletes the run record. Rejected: hashing evidence into the code tree, which would invalidate a run on every wording fix. Tested in `tests/test_gates.py` and `tests/test_settle.py`.

### D-CORRECT: `ws update <task> --case C2 "<text>" --because Dnnn`
Corrects that case, or with `--item N` adds a new one to item N. It goes through `_correct`, so it needs a known decision, goes alone, and takes a bare `--commit`. The text gets the same `(changed by Dnnn)` mark, and `marks` reads cases too. No command removes a case; a case that no longer holds is corrected to what does. Tested in `tests/test_tasks.py` and `tests/test_cli.py`.

### D-WORDS: what planners, workers and reviewers read
`PROTOCOL.md`: worker rules (link a test per case; don't change cases, propose instead), task-schema and the plan-shape line. `ws-plan`: 2 to 5 cases per item, situation and expected outcome, behaviour and not internals. `ws-review`: judge each linked test against its approved case. `ws-coordinate`: the `--case` correction. State the limits: a skipped test exits 0, and a test can be weaker than its case.

### D-EVAL: two scenarios
`cases`: a worker gets a task with two cases and a `[cases]` runner in the sample; the check requires linked tests, a passing record and gates. Stub behaviours: `cases-good`, `cases-unlinked` (must fail) and `cases-relinked` (relinks after verifying, must fail). `plan-cases`: the plan prompt for a behaviour task in a repo with `[cases]`; the check requires a seeded plan whose behaviour tasks have cases, and nothing started. The sample's other scenarios keep no `[cases]`.

## 5. Tasks

| Id | Title | Blocked by |
|---|---|---|
| AC-01 | `[cases]` config and cases on acceptance items | |
| AC-02 | Seed refuses a listed kind with no cases; validate warns | AC-01 |
| AC-03 | Evidence links and the brief's finish order | AC-01 |
| AC-04 | Verify runs cases with the probe; settle gates on them | AC-03 |
| AC-05 | `ws update --case` corrects or adds a case | AC-02, AC-03 |
| AC-06 | Protocol, templates and skill text (foreground) | AC-04, AC-05 |
| AC-07 | Eval scenarios with stub behaviours | AC-06 |
| AC-08 | End-to-end proof, evals and docs (foreground) | AC-07 |

AC-02 and AC-03 share no file and can run together. AC-04 and AC-05 can too. AC-06 and AC-08 touch `.claude/` or run paid evals, so they run in the foreground. This workstream's own tasks have no cases: the feature doesn't exist when they are seeded.

## 6. End-to-end verification

AC-08 runs the branch's CLI on a scratch repo with a `[cases]` command, quoting each step:
- seed refuses a behaviour task with no cases, then accepts it with cases;
- `ws verify` fails with an unlinked case, then with a failing linked test, then with a runner that exits 0 for a missing test, then passes;
- `ws settle` refuses after a relink, and lands after verifying again, with the cases in the queue's `verification`;
- `ws update --case` is refused without `--because`, and then works.

It confirms `ws validate` over this repo says the same as before the workstream. It adds `[cases]` to this repo's config, with `make test TESTS={test}` and `behaviour`, and shows the probe failing as it should there. It runs `make eval AGENT=claude-code`, all 12 scenarios on Opus 5.5 at medium effort, for an estimated $4 (the last 10 cost $3.04). Results go in `docs/decisions/0022-acceptance-cases.md`, and gap 4 is marked closed with its limits in `docs/spec-driven-gaps.md`.
