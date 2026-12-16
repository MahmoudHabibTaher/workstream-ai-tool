# Review loop

Feature `core/review-loop` of epic `core`, written 2026-12-16. Its status lives in the index: `ws epic show core/review-loop`. Only `ws close` marks it done.

**Summary:** Linked tests must fail before the change, each workstream gets a spec and a standards review of its whole diff before close, and a retro turns what went wrong into proposed checks, standards and pointers.

## Description

A test that passes whether or not a change exists proves nothing, and a workstream reviewed one task at a time can still leave a whole that misses its spec or the repo's standards. The review loop closes both gaps. With `[cases] tests` set, `ws verify` runs each linked test a second time on the task's base, with only the branch's test files laid on top, and the test must fail there, or pass for a case marked `holds`. Before close, the coordinator reviews the workstream's whole integrated diff on two axes, spec and standards, and turns the findings the owner accepts into fix tasks. Then `ws retro` gathers what went wrong (Gotchas, blocked reasons, proposed decisions, settle refusals, briefs over budget), and the ws-retro skill ranks it into proposed checks, standards and pointers, applying nothing without the owner's yes.

## User journeys

### J1: A worker proves a case red before green

1. A task's case is linked to a test, in a project whose config sets `[cases] tests`.
2. The worker runs `ws verify`; it runs the test on the branch, then on the base with the branch's test files laid on top.
3. The test passes on the base, so verify fails the case and names the test.
4. The worker rewrites the test so it fails without the change; verify prints `PASS base`, and settle lands the task.

### J2: The coordinator reviews a whole workstream before close

1. Every task of the workstream has landed.
2. The coordinator runs `ws review --whole -w <id>` and starts a spec reviewer and a standards reviewer on its range.
3. Each reports findings; the owner accepts some, and each accepted finding becomes a fix task.

### J3: The owner turns a retro into proposals

1. The coordinator runs ws-retro on the workstream.
2. It reads `ws retro -w <id>` and ranks the entries into proposals, each classed as a check or hook, a written standard or a pointer.
3. The owner approves some; only those are applied.

## Acceptance criteria

### AC1: With `[cases] tests` set, a linked test that passes on the task's base fails its case, and `ws settle` refuses the task.
### AC2: A case marked `holds` passes only when its test passes on both the branch and the base.
### AC3: Without `[cases] tests`, `ws verify` behaves as it did before, with no base run.
### AC4: `ws review --whole -w <id>` lists the workstream's task merges, the files they touched and other commits on those files as `foreign`.
### AC5: `ws retro -w <id>` prints Gotchas, blocked reasons, decisions proposed by tasks, settle refusals and briefs over budget, and changes nothing.
### AC6: ws-retro applies no proposal the owner hasn't approved.

## Functional requirements

### R1: The base run
`ws verify` runs each linked test on the merge base of the integration branch and HEAD, with only the branch's test files (those matching `[cases] tests`) laid on top. A non-held case must fail there; a held one must pass. A non-held case fails when the branch changes no test file.

### R2: The holds mark
A case may carry `"holds": true`, meaning behaviour that must stay as it is. `ws validate` refuses any value but true or false.

### R3: The whole-workstream range
`ws review --whole -w <id>` gives JSON with its range, the task merges, the diffstat of the paths they touched and the foreign commits on those paths; `--file <path>` adds hunks.

### R4: Two review axes
ws-review reviews for spec (acceptance and requirements) or for standards (the files `[review] standards` names, or what the reviewer finds, plus a smell baseline).

### R5: The retro digest
`ws retro -w <id> [--json]` reads only. Settle appends each refusal to a log in the runs dir, which the digest reads and says is local to the machine.

### R6: Closing
ws-coordinate's closing runs the whole review, the fix tasks the owner accepts, then the retro, then close.

## Technical requirements

### TR1: The base checkout is a throwaway
It is built from a temporary index into a temp folder and removed afterwards, never as a git worktree.

### TR2: Only exit codes are judged
On the base as on the branch, a test's verdict is its command's exit code.

### TR3: The refusal log is never committed
It lives in the runs dir, beside verify's records.

## Rules

### RULE1: A case is held only for behaviour that must stay as it is.
### RULE2: Review and retro change nothing; findings and proposals go to the owner.
### RULE3: Nothing names a stack or an agent in Python: test globs and standards come from config.
