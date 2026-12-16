# Wayfinding

Feature `core/wayfinding` of epic `core`, written 2026-12-16. Its status lives in the index: `ws epic show core/wayfinding`. Only `ws close` marks it done.

**Summary:** Grilling-style interview rounds, and decision maps (a decide tier and the ws-wayfind skill) for work too foggy to plan.

## Description

Some work is too foggy to plan: nobody can yet say what done looks like. Wayfinding gives that work a map instead of a plan. The map is a decide-tier workstream whose tickets are decisions to make (research, prototype, grilling or task), each landed by a recorded decision rather than by verify commands. Its fog holds the questions not yet precise enough to be tickets, and they graduate into tickets only through a logged decision. The ws-wayfind skill charts the map with the user, works it one ticket a session, and hands off to ws-epic, ws-feature or ws-plan once nothing is left. It never builds. Alongside it, the three interviews (ws-epic, ws-feature, ws-plan) ask in grilling rounds: every question answerable now, numbered, each with a recommended answer that yes accepts.

## User journeys

### J1: Chart a foggy idea into a map

1. The user describes an idea that is too big or unclear to plan.
2. The agent picks ws-wayfind and asks a round about the destination, each question with a recommended answer.
3. It asks a breadth-first round on the frontier, then drafts the map: Destination, fog, out of scope and typed tickets.
4. On approval it links the map to an epic (if the project has an epics folder), seeds it at the decide tier, validates and commits it.

### J2: Work one ticket of the map

1. In a fresh session the user asks to work the map.
2. The agent takes the first ready ticket, claims it and asks the user in rounds (grilling or prototype), or starts a background worker (research).
3. It writes the answer as a proposed decision and settles the ticket, which numbers the decision.
4. If an answer settles or sharpens fog, it records that with `ws decide`, and adds a ticket only `--because` that decision.
5. It stops; the next ticket gets a new session.

### J3: Hand off a finished map

1. No ticket is ready and no fog is left.
2. The agent closes the map and hands off to ws-epic, ws-feature or ws-plan, as the Destination says, in a fresh session.

## Acceptance criteria

### AC1: `ws new --tier decide` scaffolds a map, and `ws seed --from-plan` seeds one without requirements; a decide plan without a Destination is refused.
### AC2: A decide map validates with typed tickets and no verify commands under blocking verify and scope gates.
### AC3: `ws settle` refuses a ticket whose evidence proposes no closed decision, and numbers the one it lands into DECISIONS.md.
### AC4: `ws add` on a seeded map is refused without `--because <Dnnn>`.
### AC5: ws-run, given a decide map, says to use ws-wayfind and claims nothing.
### AC6: ws-epic, ws-feature and ws-plan ask a round of numbered questions, each with a recommended answer, before writing anything.

## Functional requirements

### R1: A decide tier
`ws new --tier decide` scaffolds PLAN.md with Destination, Notes, Not yet specified, Out of scope and Tickets.

### R2: Typed tickets
A ticket's kind is research, prototype, grilling or task. Grilling and prototype tickets require the user and run in the foreground.

### R3: A ticket lands on a decision
Settle refuses a ticket with no closed proposed decision. A ticket's diff touches only its evidence and its `files`.

### R4: Fog graduates by decision
New tickets on a seeded map need `--because` a recorded decision.

### R5: Grilling rounds
The three interviews and ws-wayfind ask in rounds. Each round holds every question answerable now, numbered, with a recommended answer each, and is acted on only once answered. Facts are looked up, not asked.

### R6: One ticket a session
ws-wayfind resolves one ticket a session (research tickets go to background workers) and never builds the destination.

### R7: Hand-off
A finished map is closed and handed to ws-epic, ws-feature or ws-plan.

## Technical requirements

### TR1: The tier is data
`decide` is in `tasks.TIERS` and in both schema enums; other tiers seed, validate and settle as before.

### TR2: Tickets skip the verify and adequacy gates
At settle, a ticket's scope gate always blocks, and `docs` don't widen it.

### TR3: Question tools live in adapters
Skill text names no tool. Each adapter's notes say how its question tool carries a round: up to 4 a call on Claude Code, one a call on Copilot CLI.

### TR4: Budgets hold
Always-on stays within 250 on each agent, and the wayfinder role within 3000.

## Rules

### RULE1: A map never builds; it ends in a hand-off to a spec or plan skill.
### RULE2: Nothing lands on a map without a recorded decision.
### RULE3: Questions to the user come in rounds with a recommended answer each; facts are looked up, not asked.
### RULE4: Charting links an epic only where the project keeps epics.
