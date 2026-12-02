# Decisions: Acceptance cases

Settled judgment calls, closed unless new evidence shows up. Append, never rewrite. To reverse an entry, add one that supersedes it.

Entry shape: `## Dnnn (YYYY-MM-DD, <who>): <the call>`, then the reason and the rejected alternative, ending **Closed.** or **Open.**

---

## D001 (2026-12-02, user): scope approved

The user chose test cases decided at planning and linked to tests, over matching quotes to verify logs.
Cases are required by task kind, from the project's config, on standard and full tiers; other items stay as they are.
ws verify runs each linked test and judges it by exit 0 alone, never by its output. A test runner that exits 0 when there are no tests counts as a failure; the probe with a test name that can't exist is how that is checked.
Red-before-green is left out of this workstream.
The user asked for public tools to be considered; none is adopted (see Context).
Planner's calls, approved with the plan: no Gherkin or new dependency, links live in the evidence file, one case command per project, and manual confirmation stays out.

Approved by habib on 2026-12-02. **Closed.**

## D002 (2026-12-02, AC-01): the "no [cases] command" error is raised by validation, not by every write

`tasks.validate_tasks` reports it, so `ws validate` and a seed from a plan (which runs `validate_tasks`) do. A JSON seed doesn't, though it does refuse every other case error. This is how an unknown `verify` key already behaves.
Rejected: also raising it in `_entry_errors`, which would treat this one config fact differently from verify keys. **Closed.**

## D003 (2026-12-02, AC-01): case ids match `^C[0-9]+$`, whole

Python's `\d` also takes non-ASCII digits and its `$` allows a trailing newline, and JSON Schema's does neither. The code uses `fullmatch`, so both sides accept the same ids.
Rejected: `C\d+` as the plan writes it, which differs between the two for such input. **Closed.**

## D004 (2026-12-02, AC-02): REQUIREMENT_TIERS moves from plan.py to tasks.py

`plan` imports `tasks`, and `validate_tasks` now needs the tiers too. Nothing else in `src` or `tests` named `plan.REQUIREMENT_TIERS`.
Rejected: a second copy of the tuple in `tasks.py`, and an import inside the function. **Closed.**

## D005 (2026-12-02, AC-02): a seed from a plan never prints the missing-cases warning

`seed_from_plan` calls `validate_tasks` without the tier, so a lite plan would get the warning. It drops it, as it already drops the missing-files one, and refuses the plan's own tasks instead. A task already in the queue with no case is left to `ws validate`.
Rejected: passing the tier, which would make a full plan's missing releaseImpact refuse the seed, a change for projects without `[cases]`. **Closed.**

## D006 (2026-12-02, AC-03): a test id is ASCII letters, digits and `_ . / : # -`, and starts with a letter, a digit, `_`, `.` or `/`

D-LINK asks for a safe set without naming it. This one covers dotted names, paths, `file::test` and `Class#method`, and nothing in it is read by a shell or make. Rejected: brackets and parentheses for parametrised test ids, since a shell globs or parses them once make has expanded the id unquoted; link the whole test instead. **Closed.**

## D007 (2026-12-02, AC-03): links are checked only for a task that has cases

A line such as `- C9 -> x` in another task's proof stays prose, as the scope rule requires. Rejected: reporting it as a link to an unknown case everywhere. **Closed.**

## D008 (2026-12-02, AC-04): usable links run even when another case's link is missing or unsafe

AC-03 left the caution to run nothing until `link_problems` is empty. D-RUN has an unlinked case fail while the rest run, so `run_cases` filters per id: an id that doesn't match `TEST_ID_RE` is never run and fails its case, and a link to a case the task doesn't have is not run. Rejected: running nothing on any link problem, which hides the other cases' results. **Closed.**

## D009 (2026-12-02, AC-04): a failed probe skips the tests

Once the runner exits 0 for a missing test, every case fails, so running the linked tests adds only time. The record still holds the links, with no exit. Rejected: running them anyway. **Closed.**

## D010 (2026-12-02, AC-04): a task with cases in a project without [cases] fails its cases

`ws validate` already calls that queue an error. A task without cases is untouched. Rejected: skipping the cases, so that removing the config would drop the gate. **Closed.**

## D011 (2026-12-02, AC-04): `--key` never runs the cases, and one changed link drops all earlier case results

T7's rule as written: a later full `ws verify` runs them. Rejected: running cases on every subset, and keeping the cases whose own links are unchanged. **Closed.**

## D012 (2026-12-02, AC-05): with `--item`, the caller gives the new case's id

`ws update <task> --case C3 "<text>" --item 2 --because Dnnn` adds C3, and is refused if the task already has C3. So repeating an add is refused, where repeating a correction says nothing changed.
Rejected: choosing the next free id, which would need `--case` to take a different number of values, and would add the case twice when the command is repeated. **Closed.**

## D013 (2026-12-02, AC-05): adding a case to a project with no `[cases]` command is refused

`ws validate` calls such a task an error, so the command doesn't write one. Correcting an existing case isn't refused for it, as the case is already there. Both also refuse what `ws validate` says is wrong with the task's cases.
Rejected: writing it and leaving the error to `ws validate`. **Closed.**

## D014 (2026-12-02, AC-06): the plan templates and the README stay as they are

Cases live in a plan's `ws-tasks` block, which the templates don't show. `config.py`, which the README points to, already documents `[cases]`. Rejected: repeating the rule there. **Closed.**

## D015 (2026-12-02, AC-07): the caseless planner stub seeds on the lite tier

Seed refuses a standard plan whose behaviour task has no case, so `plan-caseless` needs a way past it. Lite is exempt and is the one route that still seeds from an approved plan, so the scenario's own check has to catch it.
Rejected: `ws add` after a seed, which isn't a seeded task. **Closed.**

## D016 (2026-12-02, AC-07): the sample's case runner is `python3 -m unittest {test}`

It needs no new file, and exits 1 for a test that doesn't exist.
Rejected: a make target, which adds another file for the same result. **Closed.**
