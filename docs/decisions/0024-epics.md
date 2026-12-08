# 0024: epics gives the project specs that outlive a workstream

Workstream `epics`, 2026-12-08. A plan was the only spec, and it ended with its workstream. Epics and features are now Markdown specs in the repo that workstreams link to, and closing a workstream records which features it implemented. This closes gap 1 of [the spec-driven gaps](../spec-driven-gaps.md). Scope was approved by the owner as D001.

## What changed

- **Specs and an index** (EP-01). `ws epic new core` and `ws epic new core/login` scaffold `epics/core/EPIC.md` and `epics/core/login.md`, with Description, Requirements (`### R1`), Acceptance criteria (`### AC1`) and Rules (`### RULE1`), and index them in `epics/epics.json` as proposed. `ws epic list` and `ws epic show` print the tree. `ws validate` checks the index against the files, and fails a planned or done spec that still has a template placeholder (D002). A feature can't be called `epic` (D006).
- **Links** (EP-02). `ws new --epic E --feature E/f` and `ws link -w <ws>` record links on the registry row; a feature link brings its epic. With `[epics] required = true`, `ws new` without one is refused and `ws validate` reports every row without one. Links work on closed rows too, for backfill (D014).
- **Status** (EP-03, D009). A feature's stored status is proposed, planned, done or dropped, and it shows as active while a linked workstream is open. An epic's status comes from its features. Only `ws close` marks a feature done, and `ws epic status` refuses any change to a done feature, so a close record never names a feature that is no longer done. The owner chose this over warning or leaving it open.
- **Close** (EP-03, EP-11). `ws close` refuses until each linked feature is named `--done E/f` or `--leave-open E/f`, marks the done ones done and writes `closed.features` on the row. `ws epic show` lists "Implemented by <ws> (<commit>)". For features linked after a workstream closed, which the backfill needs, `ws close -w <ws> --record` takes the same flags and changes nothing else on the row (D026, the owner's call over leaving a known gap).
- **Tracking state** (EP-04, EP-10). Settle and `ws ready` stop a task branch that changes anything in `epics/`, and the snapshot counts the folder. The edit hook refuses only `epics.json`: spec text is prose someone has to write, and refusing it pushed agents to the shell, which the hook can't see (D025, the owner's call over refusing the whole folder).
- **Briefs and plans** (EP-06). A worker's brief gains "Rules you work under": each linked spec's `RULEn` headings and its path, capped at 1,500 characters (D030, D031). A plan may cite `E/f#R2`, and `ws seed` and `ws validate` warn when a ref doesn't resolve or names a feature the workstream isn't linked to (D032).
- **Snapshot** (EP-05). `epics` carries each epic and feature with its shown and stored status and its linked workstreams, and `revisions.epics` hashes the index. `snapshotVersion` stays 1, and the schema requires both keys (D027 to D029).
- **Text** (EP-07). The protocol's files table, `ws-plan` (choose or create the epic before creating the workstream), `ws-coordinate` (close with `--done`, `--leave-open` and `--record`), the rule map's new "Epics and features" section and the README describe all of the above.
- **Copilot adapter** (EP-12, D043). This repo now has the `copilot-cli` adapter installed, so `ws adapt copilot-cli --check` passes beside `claude-code`. The owner chose installing it over dropping that half of EP-07's acceptance.
- **Eval** (EP-08). A `plan-epic` scenario gives a planner a project that requires epics and the plain plan prompt. It passes when the new workstream links the project's epic.

## The whole run

The plan's end-to-end steps ran with the real CLI on a scratch repo:

1. With `required = true`, `ws epic new core` and `ws epic new core/login` wrote both specs, and `ws epic list` showed both proposed. `ws new w1` without `--epic` was refused: "this project has [epics] required = true: pass --epic <epic> (or --feature <epic>/<feature>)". With `--epic core --feature core/login` it printed "linked to core, core/login". Once tasks were claimed, `ws epic show core/login` printed "Login (active; stored planned)".
2. A branch that added a rule to `epics/core/login.md` stopped at settle: "FAIL the branch leaves tracking files alone: epics/core/login.md". `ws brief W1-01` listed "RULE1: Passwords are never logged" and "RULE2: Sessions expire after 30 minutes idle" under `epics/core/login.md`.
3. With the queue done, `ws close -w w1` was refused naming `core/login`, and `--dry-run` said the same. `ws close -w w1 --done core/login` closed it, and `ws epic show core` showed core done with login "Implemented by w1". `ws epic status core/login planned` was then refused: "core/login is done, and only ws close changes a done feature".
4. `ws snapshot` matched the published schema with no problems, with `snapshotVersion` 1, `revisions.epics` set, and core and core/login both done and linked to w1.
5. The backfill below ran on a scratch clone of this repo's `main`. `ws validate` then printed exactly what it printed before, with `required = true` set, and `ws new` without `--epic` was refused there.

`make eval AGENT=claude-code` passes all fourteen scenarios on Opus 5.5 at medium effort, for $4.55. In `plan-epic`, the planner was given only the plain plan prompt and linked its new workstream to the project's epic.

| Scenario | Time | Cost |
|---|---|---|
| full | 78.4s | $0.80 |
| chain | 22.8s | $0.24 |
| scope | 26.7s | $0.26 |
| verify | 19.9s | $0.23 |
| tracking | 32.1s | $0.27 |
| done | 24.7s | $0.24 |
| resume | 21.2s | $0.21 |
| leftover | 27.2s | $0.25 |
| text | 20.8s | $0.22 |
| hook | 12.2s | $0.17 |
| plan | 62.8s | $0.42 |
| cases | 41.3s | $0.33 |
| plan-cases | 61.5s | $0.43 |
| plan-epic | 67.8s | $0.48 |

## The backfill

Three epics and ten features place all 22 workstreams. Each closed workstream that built a feature is linked to it and recorded done with `--record`; the five fix-batch workstreams link only to `core`. The feature specs are filled from each workstream's summary, with its lasting scope rules as `RULEn`. Workstream-only rules, such as "fix only your task's issue", are left out.

| Epic | Feature | Workstreams |
|---|---|---|
| `core` | `core/setup` | project_adaptation |
| | `core/planning` | plan_quality, acceptance_cases |
| | `core/landing` | gate_gaps, gate_bypasses |
| | `core/specs` | epics (open: done at its own close) |
| | (epic only) | run_feedback, left_open, loose_ends, mbz_feedback, tidy_up |
| `agents` | `agents/adapters` | agent_adapters, copilot_followups |
| | `agents/measurement` | pilots |
| `views` | `views/claude-pane` | claude_pane, pane_ux |
| | `views/web` | web_ui |
| | `views/vscode` | vscode_extension, vscode_ux, vscode_followups |
| | `views/jetbrains` | jetbrains_plugin, jetbrains_ux |

The commands are in `workstreams/epics/evidence/EP-09.md`. No task branch may write `epics/`, so the coordinator runs them on `main` at close, on the owner's yes, then closes this workstream with `--done core/specs`.

## Still open, or left as is

- **Views.** No UI draws epics yet: the pane, web UI and IDE plugins read the snapshot but ignore `epics` (out of scope).
- **Gap 5, plan amendment, and gap 8, drift after close**, stay open. Close records which features a workstream built but doesn't revise a spec's text, and a closed workstream's proofs never rerun.
- **Epic specs stay as scaffolded.** The backfill fills the ten feature specs, which become done, but the three `EPIC.md` files keep their placeholders while the epics' stored status is proposed.
- **`ws commit` doesn't refuse an epics change.** Settle does, so nothing lands, but the worker hears late. Passing the epics folder to `gates.tracking_violations` in `cli.cmd_commit` fixes it.
- **A done feature can be closed done again.** A second workstream that builds more of a done feature, as `core/planning` shows, records `--done` on it without a check.
- **The JetBrains review test failed twice under `ws settle`'s post-merge check** while EP-05 landed, and passed in every other run, including the same commands on the same merged tree. The cause isn't known, and the third settle passed on Gradle's cached result.
- **Copilot evals were not run** (out of scope).
