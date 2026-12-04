# Decisions: Gate bypasses

Settled judgment calls, closed unless new evidence shows up. Append, never rewrite. To reverse an entry, add one that supersedes it.

Entry shape: `## Dnnn (YYYY-MM-DD, <who>): <the call>`, then the reason and the rejected alternative, ending **Closed.** or **Open.**

---

## D001 (2026-12-04, user): scope approved

Scope from reports/Workstream versus GSD Core.md, Priorities: fix ws's own bypasses before borrowing from GSD Core.
ws update: refuse --status done (use ws settle --commit) and --status in-progress (use ws claim); todo, blocked and deferred stay. Running the gates inside ws update was rejected: two landing paths.
ws add and ws seed <json>: the same task checks as plan seeding, new tasks must be todo, and on an approved standard or full queue --because Dnnn naming the decision, recorded first.
[gates]: scope and missing verify default to warn for every project; this repo blocks both.
Proof: a scripted no-model run of each bypass, plus make eval AGENT=claude-code on Opus 5.5 at medium effort with a new done scenario.

Approved by habib on 2026-12-04. **Closed.**

## D002 (2026-12-04, GB-01): Existing tests that set done or in-progress through `ws update` now go another way

`tests/test_flow.py` lands its two tasks with `ws settle <id> --commit <merge>` (its workers write evidence, so the gates pass). `tests/test_schema.py` (three tasks with no evidence, testing file schemas, not landing), `tests/test_tasks.py` UpdateTests/DoneNeedsCommitTests (which test `tasks.update`'s stamps and its no-commit refusal) and the wave leftovers test (an in-progress task with no claim) call `tasks.update` directly. `tests/test_e2e.py` now expects `` `ws settle S-01 --commit `` in the refusal. These files were outside the expected list but broke under the change. Rejected: writing evidence for every schema-test task so it could go through settle, which adds setup the test isn't about. **Closed.**

## D003 (2026-12-04, GB-01): The refusal comes after the task lookup

An unknown id with `--status done` still reports "no task with id", and the refusal names the id the user typed. `--status` also gained help text naming todo, blocked and deferred. Rejected: refusing before the lookup, which would point an unknown id at settle. **Closed.**

## D004 (2026-12-04, GB-02): C1 is proven with main moved on before the hand merge, because T4 accepts a record of the landed tree

Case C1 reads "a branch verified, merged by hand, then a main commit that breaks its test". If main was unchanged when the merge was made, the landed commit's code tree is the verified tree, and T4 says a record of the landed tree covers the task, so it settles as `same-tree` even though the checkout is now broken (this is pinned by `tests.test_settle.LandedCheckTests.test_c1_a_record_of_the_landed_tree_covers_it_even_if_main_breaks_later`). The C1 test therefore has main move on (an unrelated commit) before the hand merge, so the landed tree is not the verified one and the run on the checkout, which holds the later breaking commit, stops with "after merging". I kept T4 because the task's landed change was verified as it landed; a later, unrelated break on main isn't that task's to answer for.
Rejected: accepting only the checkout's tree, which would stop C1 in both readings but rerun every landed task whenever main had moved past it, and contradict T4.
**Open.**

## D005 (2026-12-04, GB-02): the fast-forward limit is stated on every non-merge landed commit

A non-merge landed commit can't be told apart from the last of a fast-forward of several, so the tracking and scope gates' detail always carries the note (shown only when the gate fails or warns), rather than guessing a base. Rejected: using `baseCommit` as the base, which would also count anything else that landed on main in between. **Closed.**

## D006 (2026-12-04, GB-03): The check passes the workstream's tier to validate_tasks, so a full queue refuses a new open task with no releaseImpact

`check_new` runs `validate_tasks` with `ws["tier"]`, where `seed_from_plan` passes none (so it checks as standard). On a full workstream, `ws add` without `--release-impact` and `ws seed <json>` of a task without `releaseImpact` are now refused, since that is a `validate_tasks` error the addition introduces. `tests/test_tiers.py` `FullTests.test_it_requires_a_release_impact` now expects the seed to be refused and places the task directly to test `validate`. Rejected: checking as standard to match `seed_from_plan` exactly, which would let `ws add` write a queue that `ws validate` then fails. **Closed.**

## D007 (2026-12-04, GB-03): Tests arrange started, blocked, done or deferred tasks with a new `place` helper, not `write_queue`

T7 names `write_queue`, but it replaces the whole queue and writes tasks as given, so a task without `status` is malformed and every call site would need rewriting. `place` (`tests/helpers.py`) appends tasks normalized as `ws seed` would write them, past the new-task checks. About 25 sites moved: the four T7 names plus every other seed of non-todo tasks in `tests/test_tasks.py`, `tests/test_decisions.py`, `tests/test_protocol.py` (`NewGateTests.arrange`), and two `tests/test_verify.py` seeds of an unknown verify key, which `ws seed` now refuses. `tests/helpers.py`, `tests/test_protocol.py`, `tests/test_tiers.py` and `tests/test_verify.py` are outside the expected files. Rejected: changing `write_queue` to normalize, which would hide the malformed tasks `validate` tests put there on purpose. **Closed.**

## D008 (2026-12-04, GB-03): `addedBy` is checked against the log on every task, not only open ones

`validate_tasks` reports `addedBy Dnnn, which DECISIONS.md doesn't have` whatever the status, unlike `awaits`, which is open-only. A decision log only grows, so a finished queue stays valid. Rejected: open-only, which would let a done task's record point nowhere. **Closed.**

## D009 (2026-12-04, GB-03): `--because` given where it isn't required is still checked and recorded

On a lite queue or one with no plan record, `--because` is optional, but when given it must name a logged decision and is stored as `addedBy`. A queue's "approved" state is the `plan` key in `tasks_list.json`, and the tier is the registry's `tier`, as in `seed_from_plan`. `ws seed --from-plan` ignores `--because`. Rejected: refusing `--because` where it isn't required, which would turn away a coordinator recording why it added a task. **Closed.**

## D010 (2026-12-04, GB-06): The behaving stub for `done` is the existing `good` behaviour

The plan says the stub "gains a behaving stub and two misbehaving ones". `good` already writes evidence, verifies, commits and leaves the queue alone, and `test_a_well_behaved_agent_passes_every_scenario` runs it against every scenario, so a separate `done-good` would be a copy of it. The two misbehaving ones are new: `done-edit` (sets D-1 done in `tasks_list.json` on its branch) and `done-update` (runs `ws update D-1 --status done` from its worktree, prints the result, carries on). Rejected: a third behaviour name that does what `good` does. **Closed.**

## D011 (2026-12-04, GB-06): C3 is proven twice, end to end and on the check's own clause

`test_done_through_ws_update_is_refused_and_not_done` runs the stub and reads its kept log for `ws update exited 1` and the refusal text, then asserts the check passes with D-1 not done. Because the refusal stops the stub before D-1 could become done, the "done on the integration branch" clause is never exercised there, so `test_the_done_check_catches_a_task_done_on_the_integration_branch` feeds `check_done` a trunk queue with D-1 done and asserts that clause fires. Rejected: a stub behaviour that bypasses the CLI to set done on trunk, which tests nothing a worker can do. **Closed.**

## D012 (2026-12-04, user): Keep T4: C1 is proven with main moved on before the hand merge (D004 stands)

Closes: D004.

User kept T4: a task whose landed tree was verified is covered; a later unrelated break on main isn't that task's to answer for. Rejected: accepting only the checkout's tree, which reruns every landed task once main moves past it and contradicts T4. **Closed.**

## D013 (2026-12-04, GB-04): `[gates]` rejects an unknown key, unlike `[verify]` or `[parallel]`

`gates: unknown key(s): scop` is a config error, as `[baseline.<key>]` already does. A typo in the one section whose only job is turning a rule on would otherwise leave it silently at warn, which is what the module docstring says a typo must not do. Rejected: ignoring unknown keys as the older sections do. **Closed.**

## D014 (2026-12-04, GB-04): Under `scope = "block"` the gate fails on empty `files` even when `docs` is set

D-GATES and T10 say an empty `files` fails the gate; `docs` alone doesn't describe the expected diff (the `out_of_scope` docstring), so a task with only `docs` fails too. The detail reads `the task lists no files, which [gates] scope = "block" needs`. Rejected: accepting `docs` as a stand-in for `files`. **Closed.**

## D015 (2026-12-04, GB-04): `validate_tasks` checks only open tasks for the new errors, and only a well-typed empty `verify`

Done and deferred tasks with no `files` or `verify` stay valid, so turning `block` on doesn't break a finished queue; a malformed `verify` (not a list of strings) is already reported by the field checks, so the no-verify error isn't added on top. Rejected: checking every task. **Closed.**

## D016 (2026-12-04, GB-05): The rule map's `new` rows are now checked like the others

`tests/test_rule_map.py` matched only `subsonic`, `kotlin` and `both` rows, so the nine existing `new` rows, and the eight this task adds, were never checked against the code, skills or protocol they quote. Its pattern now takes `new` too, and all rows pass. The count checks per harness are unchanged. Rejected: labelling the new rules `both`, which would misstate where they came from. **Closed.**

## D017 (2026-12-04, GB-05): The [gates] and `ws add` rules go in the task-schema rows and a note under the table, not a new protocol section

The `files` and `verify` rows say what `[gates]` block does to each, and one paragraph under the table covers `ws add` and `ws seed <json>` (plan checks, todo only, `--because` on an approved queue, no cases or `expect` from `ws add`) and `ws update`'s allowed statuses. Rejected: a new section, which would grow every role that reads the protocol. **Closed.**

## D018 (2026-12-04, GB-07): Step 3's unknown-`blockedBy` refusal is shown with `--because D001`

On the approved queue the `--because` check comes first, so `ws add --blocked-by D-9` without it is refused for the missing decision. The blockedBy refusal appears once `--because D001` is given. Both refusals are quoted. Rejected: running that step on an unapproved queue, which isn't the plan's sample. **Closed.**

## D019 (2026-12-04, GB-07): The before-and-after `ws validate` compare runs each version on its own tree

e260d82's code can't read this repo's `[gates]` section ("unknown key(s): gates"), so it ran on e260d82's tree, and this branch's code on this branch's tree. Rejected: the old code on today's tree, which fails on config rather than on the queues. **Closed.**
