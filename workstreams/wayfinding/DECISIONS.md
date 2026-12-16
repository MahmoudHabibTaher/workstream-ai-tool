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
