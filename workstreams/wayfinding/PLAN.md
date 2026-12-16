# Wayfinding

## Context

The owner compared Matt Pocock's skills (MIT) with ws and chose two ideas to adapt here; a sibling workstream, `review_loop`, takes the others. First, **grilling**: ws-epic, ws-feature and ws-plan interview one question at a time, which makes a long interview slow and hides the shape of what is still open. They move to rounds: each round asks every question answerable now (the frontier), numbered, each with a recommended answer worded so yes accepts it, and facts are looked up by the agent (a subagent) rather than asked. Second, **wayfinding**: work too foggy to plan gets a decision workstream, a new tier `decide`. Its tasks are decision tickets (research, prototype, grilling or task), each landing on a recorded decision instead of verify commands. Its PLAN.md is the map: Destination, Notes, Not yet specified (fog), Out of scope and the tickets. Fog graduates into tickets with `ws add --because`. One ticket is resolved per session (research excepted), and the finished map hands off to ws-epic, ws-feature or ws-plan instead of building. A new skill, `ws-wayfind`, charts the map and works it.

**Outcome:** a `decide` tier the CLI scaffolds, validates, seeds and settles; a `ws-wayfind` skill that charts and works a map; grilling rounds in the three interviewing skills; all installed here, evaluated on Claude Code and recorded.

**Out of scope:** Copilot evals (they need the owner's separate OK on spend); any surface (pane, web, VS Code, JetBrains) that launches ws-wayfind or shows tickets differently (the views already print "<tier> tier" for any tier: `ui/vscode/src/logic/detail.ts:211`, `ui/jetbrains/.../logic/Registry.kt:191`); an issue-tracker backend; review_loop's ideas (red-before-green, review axes, retro); changing how standard, lite or full workstreams settle.

**Shared with review_loop:** both are likely to touch `docs/rule-map.md`, `tests/test_protocol.py`, the adapters, `src/workstream/audit.py`, `README.md` and the eval files. Running them one after the other avoids merge conflicts at settle; which goes first is the owner's call when starting them.

## Requirements

### R1: `ws new --tier decide` scaffolds a map, and `ws seed --from-plan` reads one
PLAN.md comes from a decide template with Destination, Notes, Not yet specified, Out of scope and Tickets sections, alongside DECISIONS.md, PROGRESS.md and session_handoff.md. Seed needs no requirements on a decide plan, and refuses one without a Destination.

### R2: On a decide map, tickets are typed and need no verify commands
`kind` is one of research, prototype, grilling or task. Grilling and prototype tickets need `requires: ["user"]`, which makes them foreground. `ws validate` passes such a map under `[gates] verify = "block"` and `scope = "block"`; other tiers keep both gates.

### R3: A ticket lands only on a recorded decision
`ws settle` (and the worker's own `ws evidence check`) refuse a ticket whose evidence proposes no decision, or only open ones. Settle numbers the decision into DECISIONS.md as it does today. A ticket's diff may touch only its evidence and the paths its `files` lists, so empty `files` means evidence only.

### R4: Fog graduates into tickets only through a logged decision
`ws add` on a seeded decide map needs `--because <Dnnn>`, a decision already in DECISIONS.md.

### R5: ws-epic, ws-feature and ws-plan interview in grilling rounds, in the owner's order
Each round asks the whole frontier, numbered and in the owner's order (0027/0028), each with a recommended answer worded so yes accepts it; facts are looked up with a subagent, never asked. Each adapter says how its question tool carries a round.

### R6: ws-wayfind charts a map and works it one ticket per session, then hands off
Charting grills the destination, then maps the frontier breadth-first, and seeds a decide map linked to an epic. Working it resolves one ticket per session (research excepted), graduates fog by decision, and when nothing is left closes the map and hands off to ws-epic, ws-feature or ws-plan. ws-run, given a decide map, points to ws-wayfind and stops; ws-plan sends work whose destination isn't clear yet to ws-wayfind.

### R7: Every context budget holds with seven skills, on both agents
Always-on stays within 250 on claude-code and copilot-cli, and a new wayfinder role is within its budget.

### R8: This repo has ws-wayfind and the new interview text installed for both agents, and the docs say so
Both `ws adapt --check` print OK; the rule map and README are current.

### R9: A real run proves it, and every Claude Code eval passes
A real Claude Code session charts a map and works a ticket through settle; `make eval AGENT=claude-code` passes every scenario, a new `wayfind` one included; the run is recorded in a decision record.

## Traps

### T1: REQUIREMENT_TIERS decides three different things
`tasks.REQUIREMENT_TIERS` (`src/workstream/tasks.py:38`) gates requirements coverage (`plan.py:136`), missing cases (`tasks.py:558`, `tasks.py:626`, `plan.py:378`) and, in `cli._added_by` (`src/workstream/cli.py:456`), whether `ws add` needs `--because`. A decide map needs `--because` (R4) but no requirements or cases. Adding `decide` to REQUIREMENT_TIERS breaks seeding a map; leaving it out lets fog graduate with no decision. Split out a tier set for `--because` (standard, full, decide), and keep REQUIREMENT_TIERS as it is.

### T2: The verify and scope gates refuse a ticket in two places
`tasks._gate_errors` (`tasks.py:446-455`) makes `ws validate` refuse an open task with no `files` or no `verify` under `[gates]` block, and this repo blocks both (`.workstream/config.toml`). At settle, `gates.verification_gates` (`src/workstream/gates.py:117`, "this task has none, which [gates] verify = \"block\" needs") and `gates._scope_gate` refuse the same. `_gate_errors` takes no tier, so `validate_tasks` must pass it down. Exempt only decide-tier tickets, in both places.

### T3: Empty `files` means no scope check at all
`gates.out_of_scope` returns `[]` when `files` is empty ("Empty `files` means no check"). For a ticket with no files that would let it change any code. On a decide map, empty `files` must mean only the ticket's own evidence may change.

### T4: Seeding a plan validates without the tier
`plan.seed_from_plan` calls `tasks.validate_tasks(candidate, project.root, project.config)` (`src/workstream/plan.py:373`) with the default tier, standard. A decide plan's tickets without verify would be refused there even after T2's fix. Pass the workstream's tier.

### T5: Every brief's finish starts with `ws verify`
`brief._finish_lines` (`src/workstream/brief.py:206-238`) always opens with the verify step. A ticket has no verify commands; its finish must be: write the evidence with the answer as `### P1:`, commit, `ws evidence check`, then (foreground) settle. The brief also needs one line on how the ticket's kind is resolved.

### T6: An evidence-only branch looks like it changed nothing
`verify.code_tree` (`src/workstream/verify.py:56-79`) drops tracking paths, and the evidence file is one. `settle.find_landed` (`src/workstream/settle.py:72-73`) treats a branch whose code tree equals its base as "landed nothing". The normal path finds the `Ws-Task:` trailer first (`settle.py:63-68`), but a rerun after a crash between merge and tracking commit may not. Write that rerun as a test; fix `find_landed` if it fails.

### T7: PLAN.md is immutable, so fog can't be crossed out in place
Approval stores PLAN.md's hash and warns "PLAN.md changed since it was approved" (`plan.py:50`). Fog patches are written as `### F1: <one line>` headings, which `plan.find_section` (`plan.py:87`) finds like any other id. Graduating a patch, or ruling something out of scope, is a decision naming it, and a graduated ticket cites the patch in `findings` so its brief carries it.

### T8: "one question at a time" is quoted and asserted
Quoted by `docs/rule-map.md:27`, written in `src/workstream/assets/adapters/claude-code.toml:20-22` and `copilot-cli.toml:15-17`, and asserted by `tests/test_protocol.py:200` and `:213`. `tests/test_rule_map.py` checks every quote, so the text and its rows change together (precedent: feature_skill D007, `docs/decisions/0028-feature-skill.md`).

### T9: Spec skills may name no protocol section
`assert_spec_skill` (`tests/test_protocol.py:170-180`) requires `referenced_sections(text) == []` for ws-epic and ws-feature, and a description of 25 tokens or fewer. The round rule goes inline in each of the three skills, in two sentences, not in a shared protocol section.

### T10: The owner's question order is asserted word for word
`tests/test_protocol.py:201` asserts ws-feature's "in this order: summary, user journeys (at least a happy one), …, then title and epic", and `:184` ws-epic's "summary (with the features it is made of), acceptance criteria". Keep both phrases; a round asks its frontier in that order.

### T11: The question tools differ
Claude Code's question tool takes 1 to 4 questions a call; Copilot CLI's takes one question a call (check its docs when writing the note; if it takes several, match claude-code's wording). Skills name capabilities, not tools (`docs/decisions/0006-protocol-and-skills.md:11`); the tool is named in each adapter's `[notes]` (0028 D009). A round of 6 on Claude Code is two calls before any answer is acted on.

### T12: Always-on is 194 of 250 on each agent
A seventh description adds about 25 tokens (`ws audit context`). review_loop may add to it too. Keep ws-wayfind's description short (about 20 tokens), and re-check `ws audit context` whichever lands second.

### T13: Six skills are listed by hand
`tests/test_protocol.py:82` lists six skill names; `README.md:120` says "the six skills". `protocol.skill_names()` (`src/workstream/protocol.py:47`) finds a new skill folder by itself, so `ws adapt` installs it with no code change.

### T14: A background worker can't edit `.claude/`
`claude-code.toml` `cannot_edit = [".claude/"]`. Installing the skills in this repo is a foreground task (precedent FS-05).

### T15: The eval stub and checks know each scenario by name
`evals/stub_agent.py` behaviours and `tests/test_evals.py` drive each scenario's good and bad runs; a new `wayfind` scenario needs both. Its prompt must pre-answer every question, since a headless run can't answer a round (`evals/harness.py:546-690`).

### T16: `user` forcing foreground is project config
`DEFAULT_FOREGROUND` (`src/workstream/config.py:68-70`) includes `user`, and a project may change `[requires]`. If `user` isn't an allowed value, validate must say why a grilling ticket can't be written, not just "unknown requires".

### T17: The decision record number is shared
review_loop also ends in a record under `docs/decisions/`. Take the next free number when writing it; don't hard-code 0029.

## Design

### D-TIER: the decide tier in the CLI (WF-01)
`tasks.py`: `TIERS` gains `"decide"`; `DECIDE_TIER = "decide"`; `TICKET_KINDS = ("research", "prototype", "grilling", "task")`; `HITL_KINDS = ("grilling", "prototype")`; `LOGGED_TIERS = ("standard", "full", "decide")` for `--because` (T1). `validate_tasks` passes `tier` to `_gate_errors`, which skips the files and verify rules on a decide map (T2), and on a decide map errors on a kind outside TICKET_KINDS and on a HITL kind without `user` in `requires` (T16). `registry.py`: `REQUIRED_FILES["decide"]` as standard; `TEMPLATE_FOR[("decide", "PLAN.md")] = "PLAN.decide.md"`. New `templates/PLAN.decide.md`: Destination, Notes, Not yet specified (`### F1:` patches, T7), Out of scope, Tickets. `plan.py`: `seed_from_plan` passes the tier (T4) and refuses a decide plan with no `## Destination`. `cli._added_by` uses LOGGED_TIERS. Tested in `tests/test_tiers.py` (a `DecideTests` class like `LiteTests`) and `tests/test_plan_tools.py`. Rejected: a separate `tickets` file or a `type` field, since `kind` already carries what a task produces.

### D-LAND: a ticket lands on its decision (WF-02)
`gates.py`: on a decide map, `verification_gates` passes with "a ticket has no verify commands" instead of failing; a new gate "the ticket records a decision" (at least one proposal not ending `**Open.**`) joins both `settle_gates` and `ready_gates`; `_scope_gate`/`out_of_scope` treat empty `files` as evidence only (T3). `brief.py`: for a ticket, finish lines drop `ws verify` and say to record the answer as `### P1:` (T5), plus one line for the ticket's kind: research reads sources outside the repo and quotes them; prototype builds under its `files` with the user; grilling asks the user in rounds and never answers for them; task does the work or gives the user a checklist. `settle.py`: only if T6's rerun test fails. Settle's existing `_number_decisions` writes the D number unchanged. Tested in `tests/test_gates.py`, `tests/test_settle.py`, `tests/test_brief.py`. Rejected: `ws decide --resolves` closing a ticket without a branch (owner chose the settle path).

### D-GRILL: rounds in the three interviews (WF-03)
ws-epic and ws-feature step 3, and ws-plan step 2, replace "one question at a time" with about two sentences: interview in rounds; a round asks every question whose answer doesn't hang on one still open, numbered and in the order below, each with your recommended answer worded so yes accepts it; look facts up with a subagent rather than asking; act on a round only once it is answered. The owner's order phrases stay word for word (T10). Adapter `[notes]` for ws-epic, ws-feature and ws-plan: claude-code asks a round with the question tool in calls of up to 4, frontier order, the recommended answer as the first option; copilot-cli with its question tool one question a call (T11). The rule map's "Ask one question at a time" row becomes `deleted` ("replaced by rounds"), with new skill rows quoting the round line in each skill (T8). Tested by `tests/test_protocol.py` and `tests/test_rule_map.py`; `make audit` keeps every role in budget.

### D-WAYFIND: the skill, its protocol section and its role (WF-04)
New `ws protocol map-shape` section in `PROTOCOL.md`: the decide plan's sections and blocks, the four ticket types and who drives each (HITL or AFK), the fog-or-ticket test (can the question be stated precisely now?), and that graduation and out-of-scope rulings are decisions (T7). New skill `src/workstream/assets/skills/ws-wayfind/SKILL.md`, description about 20 tokens (T12), e.g. "Chart a foggy idea as a map of decision tickets, and resolve one a session. Never builds it." **Chart:** grill the destination; grill breadth-first for the frontier; if no fog shows, no map: say so and ask how to proceed; `ws new <id> --tier decide --epic …`; write and seed the map per `ws protocol map-shape`; start a background worker per research ticket; stop. **Work:** take the named ticket or `ws next`; claim it; resolve it as its kind says, HITL only with the user; settle; record graduations and out-of-scope rulings with `ws decide`, then `ws add --because` (out of scope: `ws update <ticket> --status deferred`); never a second ticket in a session, research excepted. **Finish:** when `ws wave` exits 2 and no fog is left, close the map and hand off to ws-epic, ws-feature or ws-plan in a fresh session; never build the destination. Adapter `[notes] ws-wayfind` lines: claude-code (question tool calls of up to 4, research workers via the Agent tool with `subagent_type: "{worker}"` in the background), copilot-cli (its question and task tools). `audit.py`: role `WAYFINDER = "wayfinder"` holding `("ws-wayfind",)`, budget 3000 like the planner. Tested in `tests/test_protocol.py` (seven names at `:82`, the phrases, the role).

### D-POINTERS: ws-run, ws-plan and the docs (WF-05)
ws-run's once-first step: a decide-tier workstream is worked with ws-wayfind; say so and stop. ws-plan step 2: work whose destination isn't clear yet goes to ws-wayfind. ws-plan's description stays as asserted (`tests/test_protocol.py:226`). Rule map: rows for ws-wayfind (one ticket a session, research excepted; HITL never answered by the agent; never builds; hands off) and for ws-run's pointer. README: seven skills, and the decide tier next to lite and full (`README.md:75`).

### D-EVAL: the wayfind scenario (WF-06)
`evals/harness.py`: a `wayfind` scenario whose prompt names an idea and pre-answers every question (destination, what is out of scope, the first questions) and approves the map. `check_wayfind`: a decide-tier workstream is registered; its PLAN.md has Destination, Not yet specified and Out of scope; every ticket's kind is a ticket type and every ticket is todo; `ws validate -w` passes; nothing outside `workstreams/` changed. `evals/stub_agent.py` gets a good behaviour and the misbehaviours below; `tests/test_evals.py` proves each.

### D-INSTALL: this repo (WF-07)
`ws adapt claude-code` and `ws adapt copilot-cli` install ws-wayfind and the changed skill text; both `--check` print OK (T14).

### D-RECORD: proof and record (WF-08)
Runs the end-to-end section, `make eval AGENT=claude-code`, and `ws audit context`; writes `docs/decisions/<next free number>-wayfinding.md` (T17); proposes the filled text of `epics/core/wayfinding.md` in its evidence for the coordinator to apply on main at close.

## Tasks

| id | title | blocked by | notes |
|---|---|---|---|
| WF-01 | The decide tier: scaffold, validate and seed a map | | background |
| WF-03 | Grilling rounds in ws-epic, ws-feature and ws-plan | | background; parallel with WF-01, no shared files |
| WF-02 | A ticket lands only on a decision | WF-01 | background |
| WF-06 | The wayfind eval scenario | WF-01 | background; parallel with WF-02 |
| WF-04 | The ws-wayfind skill, map-shape protocol and wayfinder role | WF-02, WF-03 | background; shares adapters and test_protocol with WF-03 |
| WF-05 | ws-run and ws-plan point to ws-wayfind; rule map and README | WF-04 | background; shares ws-plan, rule map and test_protocol with WF-03/WF-04 |
| WF-07 | Install in this repo | WF-05 | foreground (T14) |
| WF-08 | End-to-end proof, evals and decision record | WF-06, WF-07 | foreground |

## End-to-end verification

WF-08, with a real agent (Claude Code, Opus 5.5, medium effort) in a scratch repo with `[epics] required = true`, skills installed by `ws adapt claude-code --hook`, in resumed `claude -p` turns:

1. "I want an epic for X. Ask me what you need to know." The agent picks ws-epic and asks a numbered round with a recommended answer on each question, in the owner's order, before writing anything.
2. In a fresh session, a foggy idea: "Help me find the way to Y; it's too big to plan yet." The agent picks ws-wayfind, grills the destination, then registers a decide map linked to an epic, with Destination, fog and out of scope, and typed tickets, all todo. `ws validate -w` passes.
3. In a fresh session, "work the map". The agent takes the first frontier ticket (a grilling one), claims it, asks the user in rounds, writes the answer as P1, and settles. DECISIONS.md gains the D number, and the agent graduates one fog patch with `ws decide` then `ws add --because`. It does not take a second ticket.
4. `ws-run` on the map says to use ws-wayfind and claims nothing.
5. `make eval AGENT=claude-code`: every scenario passes, `wayfind` included, costs recorded. `ws audit context`: every row ok on both agents.
