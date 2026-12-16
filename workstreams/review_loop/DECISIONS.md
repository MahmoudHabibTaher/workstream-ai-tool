# Decisions: Review loop

Settled judgment calls, closed unless new evidence shows up. Append, never rewrite. To reverse an entry, add one that supersedes it.

Entry shape: `## Dnnn (YYYY-MM-DD, <who>): <the call>`, then the reason and the rejected alternative, ending **Closed.** or **Open.**

---

## D001 (2026-12-16, user): scope approved

Owner's decisions (2026-12-16):
1. Two workstreams, review_loop and wayfinding, each planned by its own agent.
2. Red before green by automatic overlay: ws verify also runs each case-linked test on the task's base commit with only the branch's test files laid on top, and it must fail there. A new [cases] tests = [globs] key says which files are tests. This reverses 0022's D001 (red-before-green out) at the owner's request.
3. Retro as a skill plus a digest command: ws retro -w <id> gathers Gotchas, blocked reasons, proposed decisions, settle failures and over-budget briefs; a new ws-retro skill ranks them into proposals (mechanical -> check or hook; judgement -> written standard; steering -> pointer) and applies nothing without the owner's OK.
4. Also in scope: a standards review axis, separate from ws-review's spec axis, against the repo's documented standards plus a Fowler smell baseline (as upstream code-review), and a whole-workstream review of the integrated diff before close (as upstream implement-spec).
5. The standards review runs at close only, on the whole workstream's diff; no per-task standards reviewer in ws-run.
6. Standards sources: a [review] standards = [paths] config key; with none, the reviewer discovers them and names what it used. The smell baseline always applies; a documented standard overrides it.
7. Closing order: end-to-end walk, whole review (spec and standards, fresh reviewers), each accepted finding becomes a fix task (ws decide, ws add --because) run with ws-run and reviewed again, then ws retro with ws-retro, then close.
8. A case may be marked holds: true in the plan for behaviour that must stay unchanged; its test must pass on the base overlay instead of fail.
9. The base checkout runs a new [cases] setup (default none), not [worktree] setup.
Planner's calls, approved with the plan: the base is the merge base of the integration branch and HEAD; the base run applies only to the branch record, never post-merge; a project without [cases] tests is unchanged; settle refusals are logged in the runs dir (local, uncommitted) for the digest; the whole review is limited to paths this workstream's merges touched, listing other workstreams' commits on them as foreign; ws-retro has its own audit role.

Approved by habib on 2026-12-16. **Closed.**

## D002 (2026-12-16, RL-03): `range.to` is the integration tip's resolved hash, not the branch name

`files` and `foreign` are computed against that one hash, so the JSON names the exact commit it describes; if the branch doesn't resolve, the branch name is kept. Rejected: printing the integration branch name, which moves between reads. **Closed.**

## D003 (2026-12-16, RL-03): `foreign` entries are `{commit, subject}` with the full hash

The subject is what tells a reviewer whose work it is; the touched paths are already in `files`. Rejected: listing each foreign commit's files (more git calls, and D-WHOLE doesn't ask for them). **Closed.**

## D004 (2026-12-16, RL-03): paths reach git as `:(literal)<path>` pathspecs

A path from a queue's diff could hold pathspec magic characters; literal keeps it a plain path. Rejected: bare paths. **Closed.**

## D005 (2026-12-16, RL-03): a workstream with no `baseCommit` is refused with a message, not given empty output

Without a base there is no range to read. Rejected: falling back to the merge base of the first task merge. **Closed.**

## D006 (2026-12-16, RL-01): the `ws init` template examples are `tests = ["tests/**"]` and `standards = ["docs/standards.md"]`

The commented `[cases]` and `[review]` examples in `render_default` name no language or agent (RULE2; `tests/test_no_project_literals.py` fails on `CLAUDE.md` in `config.py`). The C1 and C4 tests still use `tests/*.py` and `CLAUDE.md` as the cases say.
Rejected: `tests/*.py` and `CLAUDE.md` in the template, which name a stack and an agent. **Closed.**

## D007 (2026-12-16, RL-01): a non-boolean `holds` is refused by `ws validate`; `holds: false` is accepted and means not held

`_case_errors` reports `case C1 holds must be true or false, got 'yes'`; `held_cases` reads only `holds is True`. `ws update --case` edits the case dict in place, so it keeps `holds` without new code (C7 proves it).
Rejected: a third element on `item_cases`, per T7. **Closed.**

## D008 (2026-12-16, RL-04): a `--dry-run` settle records no refusal

A dry run is documented as "change nothing", and the log should hold only settles that were actually refused. Rejected: logging every stopped outcome including dry runs, which D-RETRO-CLI's "each stopped outcome" could be read to ask for. Tested by `tests.test_retro.RefusalTests.test_a_dry_run_records_nothing`. **Closed.**

## D009 (2026-12-16, RL-04): a refusal entry is `{task, date, why, gates}`, and the digest renders it as `{task, text}` with text `<date>: <why> (<gate>: <detail>; ...)`

Only blocking failed gates are kept. The date tells repeated refusals apart. Rejected: extra keys in the digest's entries, which D-RETRO-CLI fixes at `{task, text}`. **Closed.**

## D010 (2026-12-16, RL-04): a Gotchas section counts as empty when it is blank or reads "None" (any case, with or without the full stop)

Evidence is read from the integration checkout, or from the task's branch when the checkout has none (a task still blocked). Rejected: matching only the exact template text "None.". **Closed.**
