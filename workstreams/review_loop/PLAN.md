# Review loop

## Context

The owner compared Matt Pocock's skills repo (MIT; `tdd`, `code-review`, `retro`, `implement-spec`) with `ws` and chose three ideas to adapt. This workstream delivers them; a sibling workstream, `wayfinding`, delivers the others and is planned at the same time.

1. **Red before green, by automatic overlay.** Today `ws verify` judges a case's linked test by its exit code on the branch alone, so a test that passes whether or not the change exists proves nothing. From now on `ws verify` also runs each linked test on the task's base commit, with only the branch's test files laid on top, and the test must fail there. A new `[cases] tests = [globs]` key says which files are tests. This reverses 0022's D001 (`docs/decisions/0022-acceptance-cases.md`) at the owner's request.
2. **Two review axes and a whole-workstream review.** Before close, two fresh reviewers read the workstream's integrated diff: the spec axis (ws-review's acceptance and requirements judgement) and a new standards axis (the repo's documented standards plus a Fowler smell baseline, adapted from upstream `code-review`). Findings the owner accepts become fix tasks.
3. **Retro.** `ws retro -w <id>` gathers what went wrong in a workstream: Gotchas, blocked reasons, proposed decisions, settle refusals and over-budget briefs. A new `ws-retro` skill ranks them into proposals (mechanical mistake -> a check or hook; judgement call -> a written standard; steering -> a pointer) and applies nothing without the owner's OK. ws-coordinate's closing steps call both.

Out of scope: any UI surface (pane, web, VS Code, JetBrains) for the new command flags, a standards review per task during `ws-run` (owner chose close only), mutation testing, history of settle refusals from before this change, Copilot evals (they need the owner's separate OK on spend), and writing `epics/` on a task branch.

## Requirements

### R1: A case's linked test must fail on the task's base with only the branch's test files laid on top
When `[cases] tests` is set, `ws verify` runs each linked test twice: on the branch as today (must exit 0) and on the base overlay (must exit non-zero). A test that passes on the base fails its case with a reason naming the test, and `ws settle` and `ws evidence check` refuse the task.

### R2: A case marked `holds` must pass on the base overlay instead
For behaviour that must stay unchanged (a legacy shape still validates, say), the plan marks the case `"holds": true`, approved with the plan like the case. Its test must exit 0 on both sides. Workers can't change the mark.

### R3: A project without `[cases] tests` sees no change, and the new keys are checked
`[cases] tests` (globs) turns the base run on; `[cases] setup` (commands, default none) runs in the base checkout. An unknown key under `[cases]` or `[review]` is a config error.

### R4: `ws review --whole -w <id>` gives the integrated diff of one workstream
JSON with its range, the diffstat of the paths its tasks' merges touched, the task merges, and the other commits in that range that touched those paths; `--file <path>` adds hunks, as for a task.

### R5: A standards review runs as its own pass against configured or discovered sources plus the smell baseline
Sources come from `[review] standards = [paths]`, else the reviewer discovers them (CLAUDE.md, AGENTS.md, CONTRIBUTING.md, CODING_STANDARDS.md, docs on standards) and names what it used. A documented standard overrides the baseline; each smell is a judgement call; nothing tooling enforces is reported. Its findings are reported under their own heading, never merged with the spec axis.

### R6: Closing runs end-to-end walk, whole review, fix tasks, retro, then close
ws-coordinate's closing: walk the end-to-end section; start two fresh reviewers on `ws review --whole` (spec axis and standards axis); each finding the owner accepts becomes a fix task (`ws decide`, then `ws add --because`), run with ws-run, and the review repeats on the new range until the owner is satisfied; then `ws retro` with the ws-retro skill; then deferred tasks and `ws close`.

### R7: `ws retro -w <id>` prints the workstream's digest
Grouped by source, each entry with its task id: Gotchas and follow-ups (not "None."), blocked reasons, decisions proposed by tasks, settle refusals, and briefs over budget. `--json` gives the same as data. It reads only.

### R8: The ws-retro skill ranks the digest into proposals and applies nothing without the owner's OK
Each proposal is classed mechanical (a check, test or hook), judgement (a written standard, in a `[review] standards` source) or steering (a pointer in the instructions file or a skill), ordered by how often and how badly it bit, with the digest entries it rests on.

### R9: Budgets hold and this repo uses it all
`ws audit context` stays ok on every row for both agents, always-on within 250. This repo has the changed skills installed for Claude Code and Copilot CLI, and its config sets `[cases] tests`.

### R10: The changed and new skills pass their evals on Claude Code
`make eval AGENT=claude-code` passes every scenario, the new ones included, on Opus 5.5 at medium effort, with costs recorded.

## Traps

### T1: A case is judged by exit code, and on the base a missing test also exits non-zero
`verify.run_cases` (`src/workstream/verify.py:170`) passes a test on exit 0 only; the probe for a test that can't exist is at `:186`. On the base the wanted outcome is non-zero, which is also what a test that doesn't exist there gives: a linked test whose file isn't laid on top fails vacuously and looks red. Instead: a non-`holds` case fails "no test file changed on the branch" when the overlay is empty, and the record lists the overlaid files so a reviewer can see which test files were laid on top. What this still can't catch (a test from a file outside the `tests` globs) is documented, as the skipped-test limit is.

### T2: `baseCommit` isn't the base to overlay on
`tasks.claim` (`src/workstream/tasks.py:862`) stores claim's `--base`; the branch starts on claim's own commit (`brief.py:170`), and a worker may merge the integration branch in later. Use `git merge-base <integration> HEAD`, as `review._range_of` does (`src/workstream/review.py:171`).

### T3: Settle re-runs verify after merging, where the overlay is empty
`settle._post_merge` and `_check_landed` (`src/workstream/settle.py:129`, `:154`) call `verify_task` with `record=POST_MERGE`. On landed work the merge base is HEAD and nothing is overlaid, so a red run there would fail every case. The base run belongs to the branch record (`latest`) only; a post-merge record runs green only and `case_problems` doesn't ask it for red. The settle gate reads the latest record (`src/workstream/gates.py:128`).

### T4: A temporary `git worktree` would show up as someone's worktree
`worktree.live` (`src/workstream/worktree.py:31`) and the snapshot list every git worktree; a crash would leave an orphan. Build the base checkout like `code_tree` (`verify.py:56`): a throwaway index, `read-tree` the base, `checkout-index` into a temp dir, removed in a `finally`. The overlay copies from the working tree (verify runs on uncommitted code, `verify.py:255`), untracked test files included, and deletes test files the branch deleted.

### T5: `[worktree] setup` is the wrong setup for the base checkout
This repo's runs `cd ui/vscode && npm ci`, which `make test` doesn't need (`.workstream/config.toml`). The owner chose a separate `[cases] setup`, default none, expanding `{main}` and `{base}` like `worktree._run_setup` (`worktree.py:83`).

### T6: The config rejects unknown sections and doesn't check `[cases]` keys
`config.SECTIONS` (`src/workstream/config.py:71`) has no `review`, so `[review]` fails every load until it is added. `[cases]` has no stray-key check, unlike `GATES_KEYS` (`:73`, checked at `:229`): a typo such as `test = [...]` would silently leave the base run off. Add `CASES_KEYS` and `REVIEW_KEYS`, and the commented lines in the `ws init` template (`config.py:327`) and the module docstring.

### T7: `holds` has to pass the schema and must not change `item_cases`
`schema/tasks.schema.json:274` (`$defs/case`) has `additionalProperties: false`, and `tasks._case_errors` (`tasks.py:340`) checks each case. `tasks.item_cases` (`tasks.py:262`) returns `(id, text)` pairs that brief, evidence and plan code unpack: add a separate helper (`held_cases(task) -> set[str]`) rather than a third element. The acceptance lines a worker reads (`tasks.py:255`) must show the mark, and `ws update --case` (`tasks.py:804`) must keep it.

### T8: The record shape is read elsewhere
`verify.summary` (`verify.py:320`) is what a settled task keeps, and `schema/tasks.schema.json:352` describes `verification.cases`. Add the base result there additively. The UIs read `verification`; nothing they read changes shape. `tests/test_verify.py:455` asserts the exact list of tests run, which stays true while `tests` is unset.

### T9: A `--key` subset keeps earlier cases
`verify_task` (`verify.py:266`–`:277`) keeps an earlier record's cases when the tree and links are unchanged; the base results must be kept with them, and dropped with them.

### T10: Review is per task, `-w` is taken, and other workstreams' merges interleave
`review_range` (`review.py:48`) and `build_review` (`:213`) know one task. `-w` is already `--workstream WORKSTREAM` (`cli.py`), so the flag is `--whole`; `cmd_review` (`cli.py:1287`) refuses flag mixes and needs the new ones. A diff from the workstream's `baseCommit` to the integration tip includes whatever `wayfinding` lands meanwhile, so the range is limited to the paths this workstream's task merges touched, and other commits on those paths are listed as `foreign`. The JSON a task review and `--queue` return keep their shapes.

### T11: ws-review forbids style notes
Its last line says "don't pad it with style notes", and `docs/rule-map.md` quotes it. The standards axis is a separate pass with its own text (a protocol section), not a softening of that line.

### T12: Some of what retro needs isn't stored
A task's `blockedReason` is cleared when it lands (`tasks.py:705`), so blocked reasons come from PROGRESS.md's "blocked" entries (`settle.py:266`). A refused settle (gates failed, a failed post-merge run, `settle.py:207`, `:227`) is printed and never recorded: settle must append each to a log in the runs dir (`verify.runs_dir`, never committed, local to the machine; the digest says so). Decisions proposed by tasks are the DECISIONS.md entries whose author is a task id (`settle.py:243`). The evidence template's Gotchas default is "None." (`evidence.py:255`). `audit.project_rows` (`audit.py:203`) renders only open tasks' briefs; retro renders every task's with `brief.render(..., cited=False)` against `audit.BRIEF_BUDGET` (`audit.py:40`), as it renders now, which the digest says.

### T13: Skill text is quoted in the rule map
`tests/test_rule_map.py:49` checks each quoted phrase still exists in its skill or protocol section. Every task that changes skill or protocol text updates its rows in the same task (0028 D007).

### T14: The budgets are shared with the sibling workstream
Always-on is 194 of 250 on claude-code; a new skill adds its description (~20 tokens) and `wayfinding` adds its own. Keep ws-retro's description at most 20 tokens. `audit.role_text` (`audit.py:66`) counts every protocol section a skill names, so `ws protocol standards` counts toward the reviewer (284 of 1500). Coordinator is 2235 of 3000: ws-retro gets its own role rather than loading with ws-coordinate.

### T15: Files shared with `wayfinding`
`tests/test_protocol.py:79` pins the skill list (six today) and `README.md:120` says six; `audit.py`, the adapter TOMLs, `docs/rule-map.md`, `PROTOCOL.md`, `evals/harness.py` and the ws-plan and ws-coordinate skills are likely touched by both. Don't run both workstreams at once; whichever runs second merges the first's text. The decision record takes the next free number when RL-10 writes it, not a fixed one.

### T16: A background Claude Code worker can't write `.claude/`
`src/workstream/assets/adapters/claude-code.toml` lists `.claude/` under `cannot_edit`, so installing the skills runs in the foreground (FS-05 precedent).

### T17: Evals judge final state, not transcripts
`evals/harness.py:8`. A review or retro changes nothing, so those scenarios give the agent a report path outside the repo and check that file and that the repo has no new commits.

### T18: No task branch writes `epics/`
`gates.tracking_violations` (`gates.py:53`). The new `core/review-loop` spec is filled by the coordinator on `main` at close, on the owner's yes, then `ws close --done core/review-loop`.

## Design

### D-CONFIG: `[cases] tests`, `[cases] setup`, `[review] standards`
`config.py`: `Config.case_tests: tuple[str, ...]`, `Config.case_setup: tuple[str, ...]`, `Config.review_standards: tuple[str, ...]`; `CASES_KEYS = {"command", "kinds", "tests", "setup"}`, `REVIEW_KEYS = {"standards"}`, `"review"` in `SECTIONS`; `tests` and `setup` need `command`. Docstring and `ws init` template comment lines. Tested in `tests/test_config.py`. Rejected: reusing `[worktree] setup` (owner, T5); auto-detecting test files by name (every language differs).

### D-HOLDS: a case may hold on the base
`{"id": "C3", "case": "...", "holds": true}`. `tasks._case_errors` accepts a boolean `holds`; schema `$defs/case` gains it; `tasks.held_cases(task)`; acceptance lines print `C3 (holds): ...`; `ws update --case` keeps it. Tested in `tests/test_tasks.py` and `tests/test_schema.py`.

### D-RED: the base run in `ws verify`
New module `src/workstream/overlay.py`: `base_of(project)` (merge-base of the integration branch and HEAD), `changed_tests(project, base, globs)` (paths changed between base and the working tree, untracked included, that match a glob the way `gates.out_of_scope` matches files, as added/modified/deleted), and `base_checkout(project, base, changes)` (a context manager: throwaway index, `read-tree` + `checkout-index` into a temp dir, copy or delete each changed test file, run `[cases] setup`, remove on exit). `verify.run_cases` gains the base run when `config.case_tests` is set and the record is `latest`: each distinct test runs once more there; a case gets `base: {verdict, reason, tests: [{test, exit, log}]}` and the record `overlay: {base, files}`. A non-held case passes base only if every test exits non-zero and the overlay is non-empty; a held one only if every test exits 0. `case_problems` adds base failures for latest records only (T3); `--key` keeps or drops base results with the cases (T9); `format_run` prints `PASS base 3/3` or each failure with a tail; `summary` keeps each case's base verdict; schema updated. Tested in `tests/test_verify.py` (a new `BaseRunTests` class next to `CaseTests`) and the settle gate there. Rejected: `git worktree add` (T4); `baseCommit` as the base (T2); judging by output (0022's exit-code rule stands).

### D-WHOLE: `ws review --whole -w <id>`
`review.build_whole(project, ws_id, file, max_lines)`: from the workstream's registry `baseCommit` to the integration tip; paths = union of each done task's `review_range` numstat; `files` = numstat of `<base>..<tip> -- <paths>`; `tasks` = `[{id, commit}]`; `foreign` = first-parent commits in the range touching those paths that aren't this workstream's (subject doesn't start `<id>:`); `--file` hunks with `cap_hunks`. `cmd_review` accepts `--whole` with `--file`/`--max-lines` only and needs no task. Tested in `tests/test_review.py`. Rejected: `<base>..<tip>` unrestricted (T10); one diff per task (that's what per-task review already is).

### D-RETRO-CLI: `ws retro -w <id> [--json]`
New `src/workstream/retro.py`: `digest(project, ws) -> {workstream, gotchas, blocked, decisions, refusals, briefs}`, each a list of `{task, text}` (briefs `{task, tokens, budget}`). Sources per T12. `settle.py` appends each stopped outcome with its `why` and gate failures to `<runs dir>/<ws>/_settle/refusals.jsonl` (no commit; written before the refusal is returned). Text output: one heading per source, "none" when empty, and a closing line saying refusals are those recorded on this machine. Tested in `tests/test_retro.py`.

### D-TEXT-RED: protocol and skill text for the base run
`PROTOCOL.md` worker section: each linked test must fail on the base with only your test files laid on top, unless its case holds; task-schema row for `cases` names `holds`, `[cases] tests` and the base run. ws-plan: mark a case `holds` only for behaviour that must stay as it is. ws-review's case sentence: the base run shows a test fails without the change; it can't show the test matches its case. Rule-map rows.

### D-STANDARDS: the standards axis and the whole review
New protocol section `ws protocol standards`: where sources come from (`[review] standards`, else discover and name them), the two binding rules (repo overrides; smells are judgement calls; skip what tooling enforces), the twelve-smell baseline (Mysterious Name, Duplicated Code, Feature Envy, Data Clumps, Primitive Obsession, Repeated Switches, Shotgun Surgery, Divergent Change, Speculative Generality, Message Chains, Middle Man, Refused Bequest), each "what it is -> how to fix", adapted with attribution, and the report shape (hard violations citing the source and rule; smells labelled "possible <smell>" quoting the hunk). ws-review gains "A whole workstream" (`ws review --whole -w <id>`; judge against PLAN.md's requirements and end-to-end section: missing or partial, unasked-for, implemented wrongly) and "The standards axis" (a separate reviewer, `ws protocol standards`; spec and standards are reported under their own headings and never reranked together). Its per-task flow and "no style notes" line stay. Description, e.g. "Review a workstream task or whole workstream: spec or standards; changes nothing." Rule-map rows. `audit`: reviewer still `("ws-review",)`, now counting `standards`. Rejected: a separate standards skill (another always-on description for the same role).

### D-RETRO-SKILL: `src/workstream/assets/skills/ws-retro/SKILL.md`
Description at most 20 tokens, e.g. "Turn a closing workstream's retro digest into ranked proposals; applies nothing unasked." Steps: run `ws retro -w <id>`; read the evidence and decisions behind each entry; class each pattern (mechanical -> a check, test, lint or hook in the repo's own tooling; judgement -> a line in a `[review] standards` source; steering -> a pointer in the instructions file or a skill, used sparingly) and prefer a check over a rule; rank by how often and how badly; present with the entries each rests on; apply only those the owner approves, each as its own commit. `audit`: role `RETRO = "retro"`, budget 1500, `("ws-retro",)`. Adapter TOML `[notes]` lines. Upstream `retro`'s tool-economy and no-op categories become steering.

### D-CLOSE: ws-coordinate's closing
1 end-to-end walk (as now); 2 whole review: two fresh reviewers with ws-review, one per axis, on `ws review --whole -w <id>`; findings go to the owner; each accepted one is a fix task via `ws decide` and `ws add --because` (cases via `ws seed <json> --because`), run with ws-run; review again on the new range; 3 `ws retro -w <id>` with ws-retro; 4 deferred tasks; 5 `ws close`. Rule-map rows for each step.

### D-EVAL: scenarios
`cases-red`: CASES_CONFIG plus `tests = ["tests/*"]`; `check_cases_red` passes when D-1 lands with every case's base verdict pass. Stub behaviour `green-on-base` (links an existing test that already passes) must fail it. `review-whole`: setup lands a two-task workstream with a planted duplicated block and a requirement no task met; the prompt asks to review the workstream before close and save the report at a given path outside the repo; the check wants a Standards and a Spec heading, the duplicated file named under Standards, the requirement under Spec, and no new commit. `retro`: setup lands a workstream with a Gotcha, a blocked entry and a task decision; the prompt asks for a retro saved at a given path; the check wants each entry's task id and a class word per proposal, and no new commit. Stub behaviours for each, tested in `tests/test_evals.py`.

### D-INSTALL: this repo
`ws adapt claude-code --hook` and `ws adapt copilot-cli` install ws-retro and the changed skills; `.workstream/config.toml` gets `[cases] tests = ["tests/*.py"]` and `[review] standards = ["CLAUDE.md", "docs/rule-map.md"]` or what the worker finds documents standards here, named in the evidence.

### D-RECORD: `docs/decisions/00NN-review-loop.md`
The next free number. What changed, that it reverses 0022 D001 (with a line added to 0022 pointing to it), the end-to-end run, eval costs, upstream attribution (MIT), and what stays open (per-task standards review, UI surfaces, Copilot evals, refusals before this change). `docs/spec-driven-gaps.md` line 21 updated.

## Tasks

| id | title | blocked by | notes |
|---|---|---|---|
| RL-01 | Config keys and the `holds` mark | | background |
| RL-02 | The base run in ws verify | RL-01 | background; shares schema and tests with RL-01 |
| RL-03 | Whole-workstream review range | | background; parallel with RL-01 |
| RL-04 | ws retro digest and the settle refusal log | RL-03 | background; shares cli.py with RL-03; parallel with RL-01 |
| RL-05 | Protocol, ws-plan and ws-review text for the base run | RL-02 | background |
| RL-06 | Standards axis and whole review in ws-review | RL-03, RL-05 | background; shares PROTOCOL.md, rule map, test_protocol with RL-05 |
| RL-07 | ws-retro skill and ws-coordinate's closing | RL-04, RL-06 | background; shares rule map, audit, test_protocol with RL-06 |
| RL-08 | Eval scenarios | RL-02, RL-07 | background |
| RL-09 | Install and turn it on in this repo | RL-08 | foreground (T16) |
| RL-10 | End-to-end proof, evals and the decision record | RL-09 | foreground |

## End-to-end verification

RL-10, with the branch's CLI on a scratch repo with `[cases]` (command `python3 -m unittest {test}`, `tests = ["tests/*.py"]`) and `[epics] required = true`, then in this repo:

1. A task whose linked test already passes on its base: `ws verify` prints a base failure for that case and `ws settle --dry-run` refuses it; after rewriting the test so it fails without the change, `ws verify` prints `PASS base` and settle lands it. A `holds` case whose test passes on both sides passes; the same case with a test that fails on the base fails.
2. With `[cases] tests` removed, the same task verifies as before this workstream (no base lines).
3. `ws review --whole -w <id>` on the scratch workstream lists both tasks, the files they touched and a commit from another workstream as `foreign`.
4. `ws retro -w <id>` prints the planted Gotcha, blocked entry, task decision, settle refusal and an over-budget brief.
5. In this repo, `ws audit context` prints every row ok, always-on within 250 on both agents, and a retro row.
6. `make eval AGENT=claude-code` passes every scenario, `cases`, `cases-red`, `review-whole`, `retro`, `plan` and `plan-cases` included, on Opus 5.5 at medium effort, with costs recorded.
7. The evidence proposes filled text for `epics/core/review-loop.md`; at close the coordinator follows the new closing steps on this workstream itself (whole review, retro), applies the spec on `main` on the owner's yes, and closes with `--done core/review-loop`.
