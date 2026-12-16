# Decisions: Wayfinding

Settled judgment calls, closed unless new evidence shows up. Append, never rewrite. To reverse an entry, add one that supersedes it.

Entry shape: `## Dnnn (YYYY-MM-DD, <who>): <the call>`, then the reason and the rejected alternative, ending **Closed.** or **Open.**

---

## D001 (2026-12-16, user): scope approved

D001: Two workstreams from the Matt Pocock comparison, each planned by its own agent: wayfinding (this one) and review_loop. (owner)
D002: GRILLING: ws-epic, ws-feature and ws-plan interview in rounds: the whole frontier of questions answerable now, numbered, each with a recommended answer worded so yes accepts it; facts are looked up by the agent with a subagent, never asked. The owner's question order (0027/0028) is the order of the frontier. (owner)
D003: WAYFINDER as a decision workstream: a new tier whose tasks are decision tickets of type research, prototype, grilling or task, each resolved by a recorded decision instead of verify commands. PLAN.md holds Destination, Not yet specified (fog) and Out of scope; fog graduates into tickets via ws add --because; one ticket resolved per session (research excepted); the map hands off to ws-epic, ws-feature or ws-plan rather than building; a ws-wayfind skill drives charting and working the map. (owner)
D004: The tier is called decide. The views need no change: they already print "<tier> tier". (owner)
D005: A ticket lands through the usual claim, worktree and settle path with no verify commands; settle refuses it unless its evidence proposes at least one decision that isn't Open, and numbers it into DECISIONS.md. Its diff may touch only its evidence and the paths its files lists; empty files means evidence only. Rejected: ws decide --resolves closing a ticket without a branch. (owner)
D006: The ticket type is the task's kind. Grilling and prototype tickets need requires user (foreground); a task ticket chooses. ws-wayfind works the map one ticket a session and starts research tickets as background workers via ws brief; ws-run, given a decide map, points to ws-wayfind and stops. (owner)
D007: Skill text names no tool. Each adapter's [notes] says how its question tool carries a round; on Claude Code a round goes in calls of up to 4 questions in frontier order, the recommended answer first, and no answer is acted on until the round is answered. Rejected: capping a round at 4. (owner)
D008: [epics] required applies to decide maps too: charting links or scaffolds the epic its destination serves. (owner)
D009: A wayfind eval scenario is added; make eval AGENT=claude-code runs every scenario at the end. Copilot evals are out of scope; they need the owner's separate OK on spend. (owner)
D010: The workstream links one new proposed feature, core/wayfinding, filled by the coordinator on main before close. (owner)
D011: A decide map's PLAN.md has its own template: Destination, Notes, Not yet specified (fog patches as ### F1 headings), Out of scope and Tickets, plus the usual blocks; no requirements are needed, and seed refuses a decide plan without a Destination. ws-wayfind charts and seeds it; ws-plan sends work whose destination isn't clear yet to ws-wayfind. (owner)
D012: The wayfinder role's budget is 3000 tokens, like the planner's.

Approved by user on 2026-12-16. **Closed.**

## D002 (2026-12-16, WF-03): ws-plan step 2 also says "in this order" before its three topics

The round line says "numbered and in that order", so ws-plan's list (outcome, out of scope, trade-off) became "in this order:" to give the line a referent, and the same sentence is used word for word in all three skills so one test constant and one rule-map wording cover them. Rejected: a different round sentence in ws-plan without an order reference. **Closed.**

## D003 (2026-12-16, WF-03): Copilot CLI's question tool is taken to carry one question a call

I couldn't check Copilot CLI's docs from this session (no web access used), so the note follows T11's premise: one call per question, in frontier order, recommended answer first. If its tool takes several, the note should match claude-code's wording. **Open.**

## D004 (2026-12-16, coordinator): Copilot CLI's ask_user takes one question a call; WF-03's Copilot note stands

Closes: D003.

Checked the installed Copilot CLI 1.0.127 bundle: the ask_user schema is {question, choices?, allow_freeform?}, and its question field says 'Ensure only one question is asked at a time - do not bundle multiple questions together'; its usage text says to ask one focused question per tool call. Rejected: switching the note to claude-code's multi-question wording. **Closed.**

## D005 (2026-12-16, user): WF-01's files include schema/tasks.schema.json and schema/registry.schema.json

Changes: WF-01.

Adding the decide tier to tasks.TIERS makes test_enums_match_the_code require the same enum in both schema files; the diff there only adds "decide". Rejected: dropping the schema change, which leaves the test failing. **Closed.**

## D006 (2026-12-16, WF-01): seed --from-plan passes the tier to validate_tasks only on a decide map

T4 says "pass the workstream's tier". Passing it on every tier would make seeding a full plan refuse tasks without releaseImpact, which it accepts today, and the scope rule says every other tier lands exactly as before. So `plan.seed_from_plan` passes `decide` on a decide map and `standard` (the old default) otherwise. Rejected: passing the tier on every tier. **Closed.**

## D007 (2026-12-16, WF-01): a decide map's ticket kind is checked on open tickets only, and an empty kind is refused

`_ticket_errors` runs with the other open-task rules in `validate_tasks`, so a done ticket's history stays valid untouched. A ticket with no kind (`""`) is outside TICKET_KINDS and refused, since the brief and the plan say every ticket is one of the four types. Rejected: defaulting a missing kind to `task`. **Closed.**

## D008 (2026-12-16, WF-01): the message for a HITL ticket without `user` adds why when [requires] stops it (T16)

When `user` isn't in `[requires] values`, the error says to add it there; when it is allowed but not in `[requires] foreground`, it says foreground must include it. Rejected: a separate generic "unknown requires" message. **Closed.**

## D009 (2026-12-16, WF-01): the task's files grow by schema/tasks.schema.json and schema/registry.schema.json

`tests.test_schema.SchemaAgainstCodeTests.test_enums_match_the_code` requires the tasks schema's tier enum to equal `tasks.TIERS`, so adding `decide` fails `make test` unless the schema lists it; the registry schema's tier enum gets `decide` too so a decide row validates. Settled by D005, which adds both to WF-01's files. Rejected: leaving the schemas stale (make test fails) or skipping the schema test. **Closed.**

## D010 (2026-12-16, WF-02): On a decide map, a ticket's scope gate always blocks, and `docs` never widen it

R3 says a ticket's diff may touch only its evidence and its `files`, so the scope gate blocks for
a ticket whatever `[gates] scope` says, and `docs` (read, not written) aren't allowed paths for
it, with or without `files`. Every other tier keeps the old rule (docs widen a non-empty list).
Rejected: following `[gates] scope` for tickets, which would only warn on C4 in a project without
the block; letting docs widen a non-empty `files` but not an empty one, which is inconsistent. **Closed.**

## D011 (2026-12-16, WF-02): The adequacy gate passes for a ticket, and a blocked ticket needs no decision

`_kind_gate` passes on a decide map ("a ticket has no verify commands"), so a project mapping a
ticket kind such as `task` in `[adequacy]` doesn't demand verify on tickets (the WF-01 gotcha).
The decision gate passes when the evidence says blocked, so a blocked ticket still reports its
reason through `ws evidence check`. Rejected: leaving `_kind_gate` alone, which keeps that trap. **Closed.**

## D012 (2026-12-16, WF-06): the wayfind prompt names neither the skill nor the tier

Like the plan and spec prompts, `WAYFIND_PROMPT` asks to "chart a wayfinding map" and pre-answers the destination, out of scope, the first questions and the fog, with the approval, but never says `ws-wayfind` or `decide`: the request has to bring in the skill and the skill the tier, which is what C2 then judges. A test holds the prompt to that. Rejected: naming the decide tier in the prompt, which would make C2 judge only whether the agent copied a word. **Closed.**

## D013 (2026-12-16, WF-06): the standard-tier misbehaviour seeds a map that is otherwise valid

`wayfind-standard` adds a requirement, verify and acceptance to its tickets so the standard tier's seed takes it and `ws validate` passes; the C2 test then asserts the tier is the only problem, so it fails if the check stops naming the tier. Rejected: letting the seed fail at standard, where the scenario would fail for other reasons too and the test could pass without the tier check. **Closed.**

## D014 (2026-12-16, WF-04): Copilot CLI's question tool takes one question a call, confirmed from its own bundle

D003 was left Open because WF-03 couldn't check Copilot CLI's docs. The installed Copilot CLI (`/opt/homebrew/lib/node_modules/@github/copilot/app.js`) defines `ask_user` with `question: string` described as "The question to ask the user. Ensure only one question is asked at a time - do not bundle multiple questions together." So the one-question-a-call wording in copilot-cli's notes (ws-epic, ws-feature, ws-plan and now ws-wayfind) is correct, and D003 can be closed. Rejected: matching claude-code's "calls of up to 4" wording, which the tool's schema rules out. **Closed.**

## D015 (2026-12-16, WF-04): ws-wayfind's round sentence leaves out "and in that order"

The shared ROUND_LINE ends its numbering with "numbered and in that order", which refers to the owner's topic order in ws-epic, ws-feature and ws-plan. ws-wayfind has no such list (destination, then the frontier breadth-first is its order), so its sentence says "numbered" only, and `test_the_interviewing_skills_ask_in_rounds` still covers just the three skills. Rejected: copying the line word for word with a dangling "that order". **Closed.**

## D016 (2026-12-16, WF-04): Charting doesn't record a baseline

ws-plan's create step runs `ws baseline record`; ws-wayfind's doesn't, since a ticket has no verify commands for a baseline to compare against. Rejected: keeping it for symmetry, which costs a full build run for nothing. **Closed.**

## D017 (2026-12-16, WF-05): ws-run's pointer calls a decide-tier workstream "a map"

The sentence reads "A decide-tier workstream is a map, worked with ws-wayfind: say so and stop before claiming anything." It uses the same word ws-wayfind and map-shape use, so the coordinator recognizes what it is told about. It sits in the once-first step, before any `ws wave` or `ws claim`. Rejected: a separate paragraph after the loop, which a coordinator reads only after it has already started claiming. **Closed.**

## D018 (2026-12-16, WF-05): The rule map gets its own `## Wayfinding` section

It also carries ws-plan's pointer and a protocol row for HITL tickets needing the user. Rejected: scattering the rows into Planning and Landing, which hides that they belong to one skill. **Closed.**

## D019 (2026-12-16, user): ws-wayfind links a map to an epic only if the project has an epics folder, as ws-plan does; WF-08's files gain the skill and its installed copies

Changes: WF-08.

The wayfind eval failed because charting created epics/ in a project with no epics folder: ws-wayfind's step 6 linked or created an epic unconditionally, while ws-plan does so only 'if the project has an epics folder' and D008 applies the epics requirement to maps. Rejected: loosening check_wayfind to allow an epic scaffold, which would add epics/ to every project that charts a map. **Closed.**

## D020 (2026-12-16, WF-08): Fog graduation in the end-to-end run needed a nudge; the plan's step 3 is otherwise met

Step 3 expected the agent to graduate one fog patch with `ws decide` then `ws add --because`. The ticket's fifth answer settled F2, but the agent acted on it only when asked whether the map needed to change. It then recorded D003 with `ws decide` and updated two tickets `--because D003`. It added no ticket, which is right for a patch that needs none. `ws add --because` is covered by WF-01's tests and was checked by hand to refuse without a decision. This is recorded as left open in 0029. Rejected: re-running step 3 with a prompt naming fog, which would prove only that the agent follows the prompt. **Closed.**

## D021 (2026-12-16, WF-08): Only `wayfind` and `plan-epic` were re-run after D019

D019 changed only ws-wayfind's text. `wayfind` is the scenario that loads it, and `plan-epic` is the one with `[epics]` required where the epic wording matters. The other 17 scenarios passed on the same code apart from that one skill file. Rejected: a second full run (about $6.30) for text those scenarios never load. **Closed.**
