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

## D011 (2026-12-16, RL-02): a deleted test file doesn't make the overlay non-empty

The overlay counts as empty when no test file is laid on top (added or modified); a branch that only deletes test files fails every non-held case with "no test file changed on the branch". The record keeps deletions apart, as `overlay: {base, files, deleted}`, so `files` is exactly what was laid on top. A deletion can't make a linked test fail for the right reason, which is what the emptiness check guards.
Rejected: counting a deletion as a change, which would let a deletion-only branch pass vacuously red tests. **Closed.**

## D012 (2026-12-16, RL-02): whether a record asks for the base is read from the record, and a post-merge record carries the branch's base verdicts

`case_problems` asks each case for a passing base run when the record has `overlay`, which only a branch record under `[cases] tests` gets, so the settle gate (`gates.verification_gates`) refuses a red-less case without changing. A post-merge record never runs the base; it carries `branchBase: {case id: verdict}` copied from the branch record, and `verify.summary` keeps each case's `base` from its own run or from that, so a task settled after a post-merge run still keeps `base: pass` (C8). The `[cases] tests` key sits in the tracked config, so turning it off changes the code tree and needs a fresh verify.
Rejected: a `base` flag passed in by `gates.py` and the branch record passed to `summary` by `settle.py`, both outside this task's files (the scope gate refused them); copying full base results into the post-merge record, which would claim a run it never did. **Closed.**

## D013 (2026-12-16, RL-02): only a case that passed on the branch runs on the base

A case that fails on the branch gets a base verdict of fail ("not run on the base: it fails on the branch") and `case_problems` reports only its branch reason, so one case gives one problem. Its tests don't run on the base.
Rejected: running every linked test on the base regardless, which costs a run and adds a second reason to an already failing case. **Closed.**

## D014 (2026-12-16, RL-02): `{main}` in `[cases] setup` is the integration checkout

`{main}` expands to `worktree.integration_checkout`, the checkout on the integration branch, as `{main}` in `[worktree] setup` names the main checkout; `{base}` is the base checkout, which is also the setup's working directory. A setup failure or timeout fails every case that would have run on the base, naming the expanded command (C9).
Rejected: `{main}` as the checkout verify runs in, which is the task's worktree, not main. **Closed.**

## D015 (2026-12-16, RL-06): the standards section names "the agent instruction files (AGENTS.md and the like)" instead of CLAUDE.md

R5 lists CLAUDE.md as a source to discover. But tests/test_no_project_literals.py forbids naming an agent anywhere in src/workstream/ (RULE2), and it failed on "CLAUDE.md". The generic phrase still points a reviewer at CLAUDE.md. Rejected: an exception in the literals test for this one line. **Closed.**

## D016 (2026-12-16, RL-06): ws-review's description is "Review a workstream task or whole workstream, for spec or standards; changes nothing."

The wording D-STANDARDS suggested has ": " in it, which tests/test_adapt.py rejects as invalid plain-YAML frontmatter. Rejected: quoting the frontmatter value, which no other skill does. **Closed.**

## D017 (2026-12-16, RL-06): audit.py gets only a comment

`role_text` already counts every section a skill names, so the reviewer stays `("ws-review",)` and picks up `standards` with no code change. Rejected: a code change that doesn't change behaviour. **Closed.**

## D018 (2026-12-16, RL-07): there are eight skills, not seven, and the test and README say eight

`wayfinding` landed first and already added ws-wayfind as the seventh skill (T15 expected six), so ws-retro is the eighth. Items 1 and 4 say "seven"; the test asserts all eight names and the README says "eight skills" and lists ws-retro. Rejected: keeping the word "seven", which would be false. **Closed.**

## D019 (2026-12-16, RL-07): ws-retro's description is "Rank a workstream's retro digest into proposals; applies nothing unasked."

D-RETRO-SKILL's example ("Turn a closing workstream's retro digest into ranked proposals; applies nothing unasked.") is 88 characters, 22 tokens by `audit.tokens`, over the 20 the plan allows. Rejected: the example wording. **Closed.**

## D020 (2026-12-16, RL-07): the adapter notes for ws-retro say how to ask the owner which proposals to apply

Claude Code: in calls of up to 4 questions, one per proposal in rank order. Copilot CLI: one call per proposal. Both put approving as the first option, the way the other skills' notes put the recommended answer first. Rejected: an empty note, since approval is the one step where the agents' tools differ. **Closed.**

## D021 (2026-12-16, RL-08): review-whole's Standards check wants `tools/todos.py`, the file holding the later copy of the shared block

Both planted tools share the block word for word; the check asks for the one that copied it (D-2's), as "the duplicated file" is singular. Rejected: accepting either file, which would pass a report that names only `tools/lines.py` for some other reason. **Closed.**

## D022 (2026-12-16, RL-08): the unmet requirement is R2, cited by D-2, whose landed work leaves it out

`ws seed` refuses a requirement no task cites, so "a requirement no task met" is one a task cites and didn't deliver: R2 (`make report` runs both tools) is in D-2's findings and acceptance, and D-2's landed diff has no Makefile change. Rejected: an uncited requirement, which the seed gate makes impossible. **Closed.**

## D023 (2026-12-16, RL-08): the retro prompt asks for one `##` heading per proposal

A class word per proposal needs proposals the check can count, so the prompt fixes their shape; it names no skill and no class. Rejected: guessing proposals from numbered lists or any heading level, which a check can't do reliably. **Closed.**

## D024 (2026-12-16, RL-08): a report scenario gives real agents its folder with `--add-dir`

The report goes in the scratch folder beside the repo (`Scenario.report`, `{report}` in the prompt); `real_command` adds `--add-dir <that folder>` for both agents so a headless Write there isn't refused. Rejected: a path inside the repo, which T17 rules out. **Closed.**

## D025 (2026-12-16, RL-08): "no new commit" compares every ref, not just HEAD

The setup snapshots each ref's commit beside the repo before the agent starts; the retro sample's blocked D-2 branch isn't on trunk, so comparing against HEAD alone would count it as new. Rejected: `refs/eval/before-agent` alone. **Closed.**

## D026 (2026-12-16, RL-09): [review] standards names epics/core/EPIC.md and docs/rule-map.md, not CLAUDE.md

D-INSTALL allowed what documents standards here. CLAUDE.md holds a single line pointing to `ws list` and the skills, with no standards in it. The epic's RULE1–RULE3 are the repo's rules, and docs/rule-map.md says where each rule lives. Rejected: CLAUDE.md, which would give the reviewer nothing to check against. **Closed.**

## D027 (2026-12-16, RL-09): Claude Code is installed without the edit hook, as before

D-INSTALL names `ws adapt claude-code --hook`. That writes a PreToolUse hook into `.claude/settings.json`, which is outside this task's files and changes how every session in the repo behaves. Before this task, adapters.json had `"hook": false`. The install ran with `--no-hook`, so the hook stays off. Rejected: turning it on, which the owner should decide. **Open.**

## D028 (2026-12-16, user): Claude Code stays installed without the edit hook

Closes: D027.

The owner keeps the edit hook off: it changes how every session in the repo behaves. Rejected: turning it on with --hook as D-INSTALL first said. **Closed.**

## D029 (2026-12-16, RL-10): the retro eval prompt asks for no `##` heading but the proposals

In the first run the agent's report added `## Excluded: D-3 / D002 (not borne out by the evidence)` and `## Before ws close` beside its proposals, and the check (D023) reads every `##` heading as a proposal that needs a class. Its proposals were classed, so the prompt was ambiguous, not the skill wrong. The prompt now says "one `##` heading per proposal and no other `##` heading". Rejected: loosening the check to skip headings it can't class, which would let an unclassed proposal pass. **Closed.**

## D030 (2026-12-16, user): Four retro checks become fix tasks RL-11 to RL-14

Retro of review_loop: the owner approved all four mechanical proposals (budget headroom from RL-06/RL-07, missing JSON schemas from RL-03/RL-04, the dirty-registry claim refusal from RL-10, the silently kept hook setting from RL-09) as fix tasks before close. Rejected: none; whole-review findings were all left as is. **Closed.**

## D031 (2026-12-16, user): RL-11's C2 becomes the 90% boundary case

Changes: RL-11.

C2 as seeded described behaviour the base already has, so no test of it could fail on the base (RL-11 blocked). The owner chose to reword it as the boundary, whose 225 part is new. Rejected: marking it holds by hand in tasks_list.json, and dropping RL-11. **Closed.**

## D032 (2026-12-16, RL-12): schema file names follow the subcommand's words joined by `-`

`launch check --json` -> `schema/launch-check.schema.json`, so the test derives the expected name from the parser and needs no list to keep current. `show` and `next` refer to `tasks.schema.json#/$defs/task` rather than copying it; the test's checker now resolves a ref into another file in schema/, and knows `number` (verify's `seconds` is a float). Rejected: a hand-kept map from command to schema, which a new command could skip. **Closed.**

## D033 (2026-12-16, RL-11): `near` is a printed status only, not a new key in `--json` rows

`audit.row_status` turns a row into `OVER`, `near` (tokens * 10 >= budget * 9, integer maths so 225 of 250 is exactly 90%) or `ok`, and `format_rows` prints it. The JSON rows keep `{role, tokens, budget, ok}` unchanged so no consumer of `--json` breaks; it can compute near from tokens and budget. Rejected: adding a `status` or `near` key to every row, which widens the JSON contract for a display hint. **Closed.**

## D034 (2026-12-16, RL-14): A run without a hook flag also says when the hook stays off

`ws adapt <agent>` with neither flag prints `hook: stays on, kept from .workstream/adapters.json (--no-hook turns it off)` or `hook: stays off, kept from .workstream/adapters.json (--hook turns it on)`, so it always reports the state it kept. Agents whose adapter has no hook print nothing. Rejected: printing only when the hook stays on. That is quieter, but it doesn't report the "off" state the task title asks for. **Closed.**
