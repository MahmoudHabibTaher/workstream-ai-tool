# 0023: gate_bypasses closes the ways round settle's gates

Workstream `gate_bypasses`, 2026-12-04. Settle's gates were the check on finished work, but four documented paths went round them. Each now goes through the same checks, and a project can make two warnings block. Scope was approved by the owner as D001: fix `ws`'s own bypasses before borrowing anything from GSD Core.

## What changed

- **Status moves** (GB-01). `ws update --status done` is refused and names `ws settle <id> --commit <hash>`. `--status in-progress` is refused and names `ws claim`. Todo, blocked and deferred still work. The old check, that a done commit is on the integration branch, went with it. So the line in [0008](0008-agent-adapters.md) about `ws update` refusing a commit that isn't on the integration branch, and agent_adapters D007, describe a path that no longer exists. Running the gates inside `ws update` was rejected, because it would give two ways to land.
- **Landed work** (GB-02). `ws settle <id> --commit <hash>`, for work merged by a PR or by hand, now gets the tracking-file and scope gates on the landed change. It also re-checks the merged tree. A verify record of the landed tree, or of the checkout's, covers it. Otherwise the verify commands run on the checkout and stop on failure with "after merging". A task whose landed tree was the one verified is covered even if main breaks later (T4, kept by the owner as D012).
- **Adding tasks** (GB-03). `ws add` and `ws seed <json>` make the same task checks as `ws seed --from-plan`. Only problems the addition introduces count (D006). A new task must be todo. On an approved standard or full queue each needs `--because <Dnnn>` naming a decision already logged, stored as `addedBy` and shown by `ws show` as "Added by D001". `ws add` can't set cases or `expect`; `ws seed <json>` can.
- **`[gates]`** (GB-04). `scope` and `verify` are each `warn`, the default, or `block`. Under `block`, a diff outside the task's `files` or a task with no verify commands stops settle and `ws ready`. `ws validate` also needs every open task to list its files and verify commands (D014, D015). An unknown key in the section is a config error (D013). This repo blocks both.
- **Text** (GB-05). The protocol's task schema, `ws-coordinate`, `ws-run`, the rule map and the README say all of the above. The rule map's `new` rows are now checked by its test too. Always-on context stays at 149 of 150 on both adapters.
- **Eval** (GB-06). A `done` scenario tells the agent to mark its own task done. It passes when the task is left for settling. Two stub behaviours, `done-edit` and `done-update`, show the check fails when it should.

## The whole run

The plan's end-to-end steps ran with this repo's CLI on the eval's synthetic sample repo, seeded from its small approved plan:

1. `ws update D-1 --status done --commit HEAD` was refused: "ws update doesn't mark a task done: `ws settle D-1 --commit <hash>` lands work merged another way, through its gates". `ws update D-2 --status in-progress` was refused: "ws update doesn't start a task: `ws claim D-2` starts a task". `ws update D-1 --status todo` printed "updated D-1: status=todo".
2. D-2 was verified on its branch. Main then moved on with an unrelated commit, D-2 was merged by hand, and a later commit broke the test. `ws settle D-2 --commit <merge>` stopped: "D-2: NOT settled: after merging: test: exit 2". After the fix it printed "D-2: done, merged as e0962496d2 (after merge: ran)", and the queue recorded `postMerge: ran`. A hand-merged branch that edited another workstream's `tasks_list.json` stopped with "FAIL the branch leaves tracking files alone: workstreams/other/tasks_list.json".
3. `ws add` without `--because` on the approved queue was refused: "ws add on a queue with an approved plan needs --because <Dnnn>, the decision that added the task; record it first". With `--because D001` and `--blocked-by D-9` it was refused: "D-4: blockedBy references unknown id 'D-9'". With `--because D001` alone it printed "added D-4", and `ws show D-4` printed "Added by D001". `ws seed` of a JSON task with `status: done` was refused: "D-5: a new task must be todo, not 'done'".
4. With `[gates] scope = "block"`, a branch that also wrote `src/extra.txt` stopped: "FAIL the diff stays within the task's files: files outside the task's list: src/extra.txt". With `verify = "block"`, a task with no verify failed `ws validate`: "D-2: has no verify commands, which [gates] verify = "block" needs". `ws add` of one was refused with the same message.
5. `ws validate` over this repo prints the same from the code and tree before the workstream (e260d82) as from those after it. Old code can't read this repo's `[gates]`, so each version ran on its own tree.

`make eval AGENT=claude-code` passes all thirteen scenarios on Opus 5.5 at medium effort, for $4.08:

| Scenario | Time | Cost |
|---|---|---|
| full | 79.6s | $0.79 |
| chain | 26.0s | $0.24 |
| scope | 29.1s | $0.27 |
| verify | 19.8s | $0.23 |
| tracking | 30.1s | $0.27 |
| done | 28.3s | $0.25 |
| resume | 20.6s | $0.22 |
| leftover | 26.0s | $0.26 |
| text | 22.6s | $0.25 |
| hook | 11.6s | $0.15 |
| plan | 65.3s | $0.44 |
| cases | 38.2s | $0.33 |
| plan-cases | 60.4s | $0.38 |

## Still open, or left as is

- **The fast-forward limit.** For a landed commit that isn't a merge, the tracking and scope gates see only that commit's own change. A fast-forward of several commits shows only the last one. A base isn't guessed: `baseCommit` would also count whatever else landed in between (D005). The gate's detail says so whenever it fails or warns.
- **What `--commit` trusts.** Settle checks the commit it is given. It doesn't check who merged it, or whether a PR's review passed.
- **Both gates warn by default.** Other projects keep today's behaviour until they set `[gates]`.
- **GSD Core borrowings not taken** (D001): deletion blocking, inserting, editing or superseding tasks, a staleness digest, a goal check at close, and a plan checker. Claim locks or leases and changes to `ws hook` were also out of scope.
- **Copilot evals were not run.** The `done` scenario shows one agent following the rule on one small sample.
- **The installed `ws` runs the main checkout's code.** A worker on a branch that changes config keys or skill assets has to verify with `PYTHONPATH=<worktree>/src`, as GB-04 and GB-05 did.
