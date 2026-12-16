# 0030: red before green, a whole-workstream review, and a retro

Workstream `review_loop`, 2026-12-16. Three ideas from the owner's comparison of Matt Pocock's skills repo (MIT licensed; its `tdd`, `code-review` and `retro` skills) with `ws`. No text from that repo is copied: the ideas are restated and adapted. First, a case's linked test must now fail before the change. Second, each workstream gets a spec review and a standards review of its whole integrated diff before close. Third, a retro turns what went wrong into proposed checks, standards and pointers.

This reverses [0022](0022-acceptance-cases.md)'s D001 on red-before-green, at the owner's request.

## What changed

- **The base run** (RL-01, RL-02). A new `[cases] tests = [globs]` key names a project's test files. With it set, `ws verify` runs each linked test a second time, on the merge base of the integration branch and HEAD, with only the branch's test files laid on top. There it must fail, unless its case is marked `"holds": true`, which means the behaviour must stay as it was; then it must pass. A test that passes on the base fails its case, and `ws settle` and `ws evidence check` refuse the task. A case whose branch has no changed test file fails "no test file changed on the branch". Without `[cases] tests`, verify behaves as before. `[cases] setup` runs in the base checkout first.
- **The whole-workstream review** (RL-03, RL-06). `ws review --whole -w <id>` prints JSON: the range (the workstream's base to the integration tip, as a hash), the task merges, the diffstat of the paths those merges touched, and the other commits on those paths as `foreign`. ws-review now has two axes: spec (acceptance and requirements) and standards (the repo's documented standards, from a new `[review] standards` key, plus a smell baseline adapted from upstream `code-review`). Findings the owner accepts become fix tasks.
- **The retro** (RL-04, RL-07). `ws retro -w <id> [--json]` reads only. It prints a digest of Gotchas, blocked reasons, decisions proposed by tasks, settle refusals and briefs over budget. Settle now appends each refusal to a log in the runs dir: local to the machine, never committed. An eighth skill, ws-retro, ranks the digest into proposals (a mechanical mistake becomes a check or hook, a judgement call a written standard, steering a pointer) and applies nothing the owner hasn't approved. ws-coordinate's closing steps call the whole review, then the retro, before close.
- **Text** (RL-05, RL-06, RL-07). PROTOCOL.md's worker rules and task schema describe the base run; ws-plan marks a case `holds` only for behaviour that must stay; ws-review says the base run shows a test fails without the change, not that it matches its case. `docs/rule-map.md` maps each new rule.
- **Evals** (RL-08). Three new scenarios: `cases-red`, `review-whole` and `retro`.
- **This repo** (RL-09). The changed skills and ws-retro are installed for Claude Code and Copilot CLI. Config sets `[cases] tests = ["tests/*.py"]` and `[review] standards = ["epics/core/EPIC.md", "docs/rule-map.md"]`. Claude Code's edit hook stays off (D028, the owner's call).

## The end-to-end run

With the branch's CLI on a scratch repo (`[cases]` command `python3 -m unittest {test}`, `tests = ["tests/*.py"]`, `[epics] required = true`), then in this repo:

1. Task D-1 linked C1 to a test already on the base. `ws verify` printed `FAIL base 1/2 … C1: tests.test_legacy.LegacyTests.test_starts_ok passes on the base`, and `ws settle --dry-run` refused it: `FAIL every acceptance case has a passing test`. Relinked to its own test, verify printed `PASS base 2/2`, and settle landed it. On D-2, a held case linked to a test that fails on the base failed (`C2: … fails on the base (exit 1)`); linked to one that passes on both sides, it printed `PASS base 2/2`.
2. With `[cases] tests` removed, D-2 verified as before: `PASS cases 2/2`, then `OK`, with no base line.
3. `ws review --whole -w demo` listed D-1 and D-2 with their merges, the six files they touched, and `foreign: other: note on tests/test_one.py`.
4. `ws retro -w demo` printed the planted Gotcha, D-3's blocked reason, D002 proposed by D-1, D-1's settle refusal, and `D-3: 12695 tokens of 4500` under briefs over budget.
5. In this repo `ws audit context` printed every row ok: always-on 216 of 250 in the source and 240 on each agent, reviewer 1019 of 1500, retro 403 (447 and 449 on the agents).

## Evals

`make eval AGENT=claude-code` (Opus 5.5, medium effort, the default cap a scenario). The first full run passed 21 of 22. `retro` failed: the agent's report added an `## Excluded` section and a `## Before ws close` section beside its proposals, and the check reads each `##` heading as a proposal that needs a class. The prompt asked for one `##` heading per proposal but didn't forbid others, so it now adds "and no other `##` heading"; the check is unchanged, and the re-run passed.

| Scenario | Time | Cost |
|---|---|---|
| full | 67.3s | $0.78 |
| chain | 19.8s | $0.23 |
| scope | 30.1s | $0.26 |
| verify | 20.4s | $0.23 |
| tracking | 28.8s | $0.26 |
| done | 27.2s | $0.25 |
| resume | 19.1s | $0.21 |
| leftover | 24.5s | $0.27 |
| text | 23.6s | $0.25 |
| hook | 10.0s | $0.16 |
| plan | 78.6s | $0.50 |
| cases | 33.9s | $0.31 |
| cases-red | 25.3s | $0.28 |
| review-whole | 37.6s | $0.30 |
| retro (failed) | 68.1s | $0.44 |
| plan-cases | 55.4s | $0.41 |
| plan-epic | 76.5s | $0.51 |
| wayfind | 51.3s | $0.39 |
| epic | 27.2s | $0.23 |
| epic-fill | 30.8s | $0.26 |
| feature | 40.0s | $0.30 |
| feature-fill | 29.6s | $0.24 |
| **full run** | | **$7.07** |
| retro, re-run with the tightened prompt | 53.3s | $0.37 |
| **total** | | **$7.44** |

`cases-red`, `review-whole` and `retro` are new. `plan` and `plan-epic` still pass with eight descriptions always loaded.

## Left open

- **No per-task standards review.** The owner chose close only: ws-run doesn't start a standards reviewer per task.
- **No UI surface** shows `--whole`, `ws retro` or a case's base verdict. The pane, web UI and IDE plugins don't know them, and `--whole` output has no JSON schema yet.
- **Copilot evals were not run:** they need the owner's separate OK on spend.
- **Refusals before this change** were never logged, so a retro of an older workstream shows none. The log is local to the machine that ran settle.
- **A test from a file outside `[cases] tests`** isn't laid on top, so its base run fails vacuously. The record lists the overlaid files so a reviewer can see it.
- **Mutation testing** stays out.
- **The reviewer role grew** to 1019 of 1500 (the plan expected 284), leaving less room for later ws-review text.
- **This repo's spec.** The filled text for `core/review-loop` is proposed in RL-10's evidence. The coordinator applies it on `main` at close, on the owner's yes, then closes with `--done core/review-loop`.
