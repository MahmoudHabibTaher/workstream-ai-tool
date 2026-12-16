---
name: ws-epic
description: Write or fill epic specs (outcome, acceptance, rules). Never plans work.
---

# Write an epic spec

The deliverable is a filled, approved epic spec under the epics folder, committed. Nothing else: no workstream, no code, no feature specs.

1. **Orient.** `ws epic list` shows the tree and which ids are taken; `ws epic show <ref>` shows one. Read related specs and decision records: they stay binding. If the work duplicates an existing epic, stop and say so.
2. **Create or fill.** Either create a new epic, or fill a proposed epic spec that still has placeholders. A planned or done spec isn't filled again: say so and stop. A feature spec, new or to fill, goes to the ws-feature skill.
3. **Interview.** Ask the user only what the code and docs can't answer, in this order: summary (with the features it is made of), acceptance criteria that hold once those features are together, then title. Interview in rounds: a round asks every question answerable now (none hangs on one still open), numbered and in that order, each with your recommended answer worded so yes accepts it, and is acted on only once answered. Look facts up with a subagent rather than asking. Ask no requirements and no journeys: the features carry them. Don't ask for rules: propose them from the answers.
4. **Write.** For a new one, `ws epic new <epic> --title "..." --summary "..."`. Then fill the three sections of its `.md` and leave no `{{...}}` placeholder:
   - Description: the outcome, who it is for, and the features that make it up.
   - Acceptance criteria: one `### AC1: <one line>` heading each, something someone could check.
   - Rules: one `### RULE1: <one line>` heading each, one short line, since a worker's brief carries them.
   Number each kind from 1 and never reuse an id within a spec.
5. **Approve and store.** Show the text. Only after the user approves it, run `ws epic status <ref> planned`, then `ws validate`, fix what it reports, and commit as `<epic>: spec`.
6. **Stop.** Report the epic's ref, and the features it names for the ws-feature skill to write. Planning a workstream is `ws-plan`'s job, in its own session.

Never run ws new or create a workstream, and never edit `epics.json` by hand: only the CLI writes the index. Edit only the `.md` spec text.

## On Copilot CLI

Ask a round with the question tool, which takes one question a call: one call per question, in frontier order, the recommended answer as the first choice.
