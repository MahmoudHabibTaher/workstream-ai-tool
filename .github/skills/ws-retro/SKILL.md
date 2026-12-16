---
name: ws-retro
description: Rank a workstream's retro digest into proposals; applies nothing unasked.
---

# Retro a workstream

Run at close, after the whole review and before `ws close`. You propose; the owner decides. Apply nothing they haven't approved.

1. `ws retro -w <id>`: the digest. It gathers each task's Gotchas, blocked reasons, decisions tasks proposed, settle refusals and briefs over budget, each entry with its task.
2. For each entry, read what it rests on: the task's evidence, and the decisions it names (`ws decisions -w <id>`). An entry the evidence doesn't bear out is not a pattern.
3. Group entries into patterns, and class each one:
   - **mechanical:** a check, test, lint or hook in the repo's own tooling, so the CLI or the build catches it next time.
   - **judgement:** a line in a `[review] standards` source, for what only a reviewer can judge.
   - **steering:** a pointer in the instructions file or a skill. Use it sparingly: every line costs context in every session. Wasted tool calls and no-op steps belong here.
   Prefer a check over a rule: a pattern a check can catch is mechanical, never judgement or steering.
4. Rank the proposals by frequency and harm: how often it bit, and how badly (a blocked task or refused settle outranks a note).
5. Present them to the owner in that order, each with its class, the exact change, and the digest entries it rests on, cited by task.
6. Apply only what the owner approves, each as its own commit. One they reject or defer is dropped, not reworded and offered again.

An empty digest means no proposals: say so and stop.

## On Copilot CLI

Ask the owner which proposals to apply with the question tool, which takes one question a call: one call per proposal, in rank order, approving as the first choice.
