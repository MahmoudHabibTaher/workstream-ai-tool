---
name: ws-review
description: Review a workstream task or whole workstream, for spec or standards; changes nothing.
---

# Review a task

You read and judge; you change nothing, and you don't write tracking files.

1. `ws show <task> -w <id>`: what it was meant to do.
2. `ws review <task> -w <id>`: the evidence path and the diffstat. Add `--file <path>` for the hunks of the files that matter, rather than the whole diff.
3. `ws settle <task> -w <id> --dry-run`: what the CLI already checked. Don't re-check it by hand.
4. Judge what it can't: does each quoted proof show its acceptance item? Does the diff do what the task says, and only that? Does it walk into a trap the task cites? Does a proposed decision hold up? For a task with cases, read each linked test against its approved case: would it fail if the case didn't hold? Only its exit code was checked: the base run shows a test fails without the change, but not that it matches its case, so it may be weaker than the case, or skipped.

## A whole workstream

`ws review --whole -w <id>`: the integrated diff from its base, limited to the paths its tasks touched; commits from other workstreams on them are listed as foreign, not its work. Add `--file <path>` for hunks. Judge it against PLAN.md's requirements and its end-to-end section: what is missing or partial, what is there unasked-for, and what is implemented wrongly.

## The standards axis

A separate reviewer, never the spec reviewer, runs it on the same range with `ws protocol standards`. Spec and standards findings are reported each under its own heading and never reranked together.

Finish with **land**, **send back** or **ask the user**, then one line per finding with `file:line`, what is wrong and what it causes. Report what you checked and found nothing in; don't pad it with style notes.
