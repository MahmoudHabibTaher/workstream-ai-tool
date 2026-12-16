---
name: ws-wayfind
description: Chart a foggy idea as a map of decision tickets, and resolve one a session. Never builds it.
---

# Wayfind

A map is a decide-tier workstream whose tasks are tickets, each resolved by a decision, not code. Follow `ws protocol map-shape`. A map ends in a handoff, never in the thing itself: never build the destination, even if asked to carry on.

## Chart a map

1. **Orient.** `ws list --all` shows what exists and which names and prefixes are taken. If a map or workstream already covers this, stop and say so. Read the project's own instructions.
2. **Grill the destination:** where this should end up, and what it is not. Interview in rounds: a round asks every question answerable now (none hangs on one still open), numbered, each with your recommended answer worded so yes accepts it, and is acted on only once answered. Look facts up with a subagent rather than asking.
3. **Grill the frontier breadth-first:** every question one step from what is known, before going deeper on any. Each that can be stated precisely now is a ticket; the rest is fog.
4. **If no fog shows, make no map:** say so, and ask the user how to proceed (ws-epic, ws-feature or ws-plan).
5. **Write the map** per `ws protocol map-shape` and `ws protocol task-schema`, and present it compactly. Approving it creates the map; it starts nothing.
6. **Create it.** If the project has an epics folder, choose the epic its destination serves (`ws epic list`), or create it with `ws epic new <epic> --title "..." --summary "..."`, and pass it to the `new` command below as `--epic <epic>`.
   ```
   ws new <id> --tier decide --title "..." --summary "..." --prefix <PREFIX>
   ws seed -w <id> --from-plan <plan file> --approved-by <who>
   ws validate -w <id>
   ```
   Commit the folder and the registry as `<id>: plan`.
7. **Start research workers:** for each ready research ticket, `ws claim --commit -w <id> --by <label> <ticket>` and `ws worktree create -w <id> <ticket>`, then a background worker whose whole prompt is: run `ws brief <ticket> -w <id>` and follow it.
8. **Stop.** Report the map, its tickets and the first one to work, in a fresh session.

## Work the map

One ticket a session, research excepted: research tickets may run as background workers alongside it.

1. `ws wave -w <id>`. Land finished research first: `ws settle -w <id> <ticket>`.
2. **Take one ticket:** the one the user named, or `ws next -w <id>`. Claim it alone, `ws worktree create -w <id> <ticket>`, then follow `ws brief <ticket> -w <id>` yourself, landing step included.
3. **Resolve it as its kind says.** Resolve a grilling or prototype ticket only with the user, in rounds as above; never answer for them.
4. **Settle it:** `ws settle -w <id> <ticket>`. It lands only on a decision.
5. **Graduate fog** an answer made precise: record it with `ws decide "..." --why "..." -w <id>` naming the patch, then `ws add --because <Dnnn>` with the patch in `--findings`. Ruling a ticket out of scope is a decision too: `ws decide`, then `ws update <ticket> --status deferred --commit -w <id>`.
6. **Stop.** Never a second ticket in a session. Report what was decided and the next ticket.

## Finish

When `ws wave -w <id>` exits 2 and no fog is left (every patch graduated or ruled out of scope), close the map: `ws close -w <id>`, committed as `<id>: close`. Then hand off to ws-epic, ws-feature or ws-plan, as the Destination says, in a fresh session. Never build the destination.

## On Copilot CLI

Ask a round with the question tool, which takes one question a call: one call per question, in frontier order, the recommended answer as the first choice. Start each research worker with the `task` tool: agent type `ws-worker`, `mode: background`, and `model` set to the model you are running as. It runs in the worktree `ws worktree create` already made.
