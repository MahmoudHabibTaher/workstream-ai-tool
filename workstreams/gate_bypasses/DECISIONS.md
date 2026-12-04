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
