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
