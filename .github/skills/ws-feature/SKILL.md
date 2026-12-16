---
name: ws-feature
description: Write or fill one feature spec (journeys, acceptance, requirements). Never plans work.
---

# Write a feature spec

The deliverable is one filled, approved feature spec under the epics folder, committed. Nothing else: no plan, no code.

1. **Orient.** `ws epic list` shows the tree and which ids are taken; `ws epic show <ref>` shows one. Read related specs and decision records: they stay binding. If the work duplicates an existing feature, stop and say so.
2. **Create or fill.** Create or fill one feature: a new one, or a proposed spec that still has placeholders. A proposed scaffold in the old shape (a `## Requirements` section) is rewritten to the six sections below. A planned or done spec isn't filled again: say so and stop.
3. **Interview.** Ask the user only what the code and docs can't answer, in this order: summary, user journeys (at least a happy one), acceptance criteria, functional requirements, technical requirements, then title and epic. Interview in rounds: a round asks every question answerable now (none hangs on one still open), numbered and in that order, each with your recommended answer worded so yes accepts it, and is acted on only once answered. Look facts up with a subagent rather than asking. Don't ask for rules: propose them from the answers.
4. **Write.** If the epic doesn't exist yet, scaffold it with `ws epic new <epic> --title "..." --summary "..."` and leave it proposed for the ws-epic skill to fill: never fill the epic yourself. For a new feature, `ws epic new <epic>/<feature> --title "..." --summary "..."`. Then fill the six sections of its `.md` and leave no `{{...}}` placeholder:
   - Description: what the feature does for its user.
   - User journeys: one `### J1: <one line>` heading each, with numbered steps; J1 is the happy path.
   - Acceptance criteria: one `### AC1: <one line>` heading each, something someone could check.
   - Functional requirements: one `### R1: <one line>` heading each, with a short body.
   - Technical requirements: one `### TR1: <one line>` heading each, with a short body.
   - Rules: one `### RULE1: <one line>` heading each, one short line, since a worker's brief carries them.
   Number each kind from 1 and never reuse an id within the spec.
5. **Approve and store.** Show the text. Only after the user approves it, run `ws epic status <ref> planned`, then `ws validate`, fix what it reports, and commit as `<epic>/<feature>: spec`.
6. **Stop.** Report the feature's ref, and any epic you scaffolded for ws-epic. Planning a workstream is `ws-plan`'s job, in its own session.

Never run ws new or create a workstream, and never edit `epics.json` by hand: only the CLI writes the index. Edit only the `.md` spec text.

## On Copilot CLI

Ask a round with the question tool, which takes one question a call: one call per question, in frontier order, the recommended answer as the first choice.
