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
