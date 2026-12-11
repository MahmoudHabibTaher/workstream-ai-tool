---
name: ws-epic
description: Write or fill epic and feature specs (requirements, acceptance, rules). Never plans work.
---

# Write an epic or feature spec

The deliverable is filled, approved specs under the epics folder, committed. Nothing else: no workstream, no code.

1. **Orient.** `ws epic list` shows the tree and which ids are taken; `ws epic show <ref>` shows one. Read related specs and decision records: they stay binding. If the work duplicates an existing epic or feature, stop and say so.
2. **Create or fill.** Either create a new epic and its features, or fill a proposed spec that still has placeholders. A planned or done spec isn't filled again: say so and stop.
3. **Interview.** Ask the user only what the code and docs can't answer, one question at a time: who it is for, the outcome, what is out of scope.
4. **Write.** For a new one, `ws epic new <epic> --title "..." --summary "..."`, then `ws epic new <epic>/<feature> --title "..." --summary "..."` for each feature. Then fill the four sections of each `.md` and leave no `{{...}}` placeholder:
   - Description: what it delivers and for whom.
   - Requirements: one `### R1: <one line>` heading each, with a short body.
   - Acceptance criteria: one `### AC1: <one line>` heading each, something someone could check.
   - Rules: one `### RULE1: <one line>` heading each, one short line, since a worker's brief carries them.
   Number each kind from 1 and never reuse an id within a spec.
5. **Approve and store.** Show the text. Only after the user approves it, run `ws epic status <ref> planned` for each spec you wrote, then `ws validate`, fix what it reports, and commit as `<epic>: spec`.
6. **Stop.** Report the specs and their refs. Planning a workstream is `ws-plan`'s job, in its own session.

Never run ws new or create a workstream, and never edit `epics.json` by hand: only the CLI writes the index. Edit only the `.md` spec text.

## On Copilot CLI

Ask with the question tool, one at a time.
