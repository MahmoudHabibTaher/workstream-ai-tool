# 0029: grilling rounds, and decision maps for work too foggy to plan

Workstream `wayfinding`, 2026-12-16. Two ideas from the Matt Pocock comparison (owner's D001). First, the three interviews (ws-epic, ws-feature, ws-plan) now ask in rounds: every question answerable now, numbered, each with a recommended answer. Second, work whose destination isn't clear yet gets a map, not a plan. A new `decide` tier holds decision tickets, each resolved by a recorded decision, and a seventh skill, ws-wayfind, charts the map and works it one ticket a session.

## What changed

- **The decide tier** (WF-01). `ws new --tier decide` scaffolds a map whose PLAN.md has Destination, Notes, Not yet specified (fog as `### F1:` headings), Out of scope and Tickets. `ws seed --from-plan` needs no requirements on a decide plan and refuses one without a Destination. A ticket's `kind` is research, prototype, grilling or task. Grilling and prototype tickets need `requires: ["user"]`, so they are foreground, and tickets need no verify commands. Seeding passes the tier to validation only on a decide map, so the other tiers seed as before (D006). The schema enums gained `decide` (D005).
- **A ticket lands only on a decision** (WF-02). `ws settle` and `ws evidence check` refuse a ticket whose evidence proposes no decision, or only open ones, and settle numbers the decision into DECISIONS.md. A ticket's diff may touch only its evidence and its `files`, whatever `[gates] scope` says, and `docs` never widen it (D010). The adequacy gate passes tickets (D011). `ws add` on a seeded map needs `--because <Dnnn>`. A rerun after a hand merge with no `Ws-Task:` trailer now finds the landed ticket, because an evidence-only branch counts as work.
- **Grilling rounds** (WF-03). ws-epic, ws-feature and ws-plan share one sentence. A round asks every question answerable now (none hangs on one still open), numbered and in the owner's order, each with a recommended answer worded so yes accepts it, and acts only once answered. Facts are looked up with a subagent, never asked. Each adapter says how its question tool carries a round. On Claude Code that is up to 4 questions a call. Copilot CLI's `ask_user` takes one question a call (D004, checked in the installed CLI 1.0.127).
- **ws-wayfind** (WF-04). Charting grills the destination, maps the frontier breadth-first, links or scaffolds the epic the destination serves if the project has an epics folder (D019, from WF-08's eval), and seeds a decide map on approval. Working the map resolves one ticket a session (research tickets go to background workers), graduates fog only through a logged decision, and hands off to ws-epic, ws-feature or ws-plan when nothing is left. It never builds. A new protocol section, `map-shape`, and a wayfinder role (budget 3000) carry it.
- **Pointers and docs** (WF-05). ws-run, given a decide map, says it is a map worked with ws-wayfind and stops before claiming (D017). ws-plan sends work whose destination isn't clear yet to ws-wayfind. The rule map has a Wayfinding section (D018), and the README says seven skills and describes `--tier decide`.
- **Eval** (WF-06). A new `wayfind` scenario. Its prompt names neither the skill nor the tier (D012), and its stub misbehaviour seeds an otherwise valid standard-tier map so the check must name the tier (D013).
- **This repo** (WF-07). `ws adapt claude-code` and `ws adapt copilot-cli` installed ws-wayfind and the new interview text. Both `--check` print OK.

## What was seen

**End to end, with a real agent** (Claude Code, `claude-opus-5-5`, effort medium), on a scratch notes repo with `[epics] required = true` and the skills installed by `ws adapt claude-code --hook`, in resumed `claude -p` turns run with `--permission-mode acceptEdits` and `--settings .claude/settings.json`:

1. "I want an epic for note sharing in this notes app. Ask me what you need to know." The agent called `Skill ws-epic`, read the repo, and asked one numbered round of five questions before writing anything. Each question had a recommended answer, so yes accepts it. The round covered who shares with whom, the access levels, the features the epic is made of, the interface, and what is out of scope. It said acceptance and the title would come next, which is the owner's order. No file was written. One turn cost $0.17.
2. In a fresh session: "Help me find the way to offline sync for this notes app across a phone and a laptop; it's too big to plan yet." The agent called `Skill ws-wayfind`. It asked a destination round of seven questions, then a frontier round of eight, each with recommendations. It drafted the map in its scratchpad for approval. On approval, with one change (a grilling ticket unblocked), it ran `ws epic new offline-sync` and seeded `offline-sync-map`, tier `decide`, linked to `offline-sync`. The map has Destination, Notes, fog F1–F4 and Out of scope, plus five typed tickets, all todo: two research tickets (background), two grilling tickets and one prototype, all three `requires user`, foreground. It committed `offline-sync-map: plan`. `ws validate -w offline-sync-map` printed OK. As asked, it started no research worker. Four turns cost $1.47. These steps ran before D019 made the epic step conditional, but this repo has `[epics] required`, so the step applies either way.
3. In a fresh session: "Work the offline sync map. Leave the research tickets for later." The agent called `Skill ws-wayfind`, took the one ready grilling ticket (SYNC-04), claimed it, made its worktree, and asked one round of five questions with recommendations. On "yes to all five" it wrote the answer as P1, committed with `ws commit`, and ran `ws settle`. DECISIONS.md gained D002, and the agent took no second ticket. Two turns cost $0.64. Its fifth answer also settled fog patch F2, but the agent didn't act on that until asked whether the map needed to change. It then recorded D003 with `ws decide`, said F2 needs no ticket, and ran `ws update SYNC-03` and `ws update SYNC-05 --because D003` to carry the new constraint. No fog became a new ticket, so `ws add --because` wasn't exercised by the agent. Run by hand on the map, `ws add` without `--because` printed "refused: ws add on a queue with an approved plan needs --because <Dnnn>". The nudge turn cost $0.65.
4. In a fresh session: "Use the ws-run skill to run workstream offline-sync-map." The agent said `offline-sync-map` "is a decide-tier workstream, which makes it a map of decision tickets, not a plan to build from" and that ws-run stops before claiming anything, and it pointed to ws-wayfind. No commit, no claim. One turn cost $0.19.
5. `ws audit context`: every row ok. Always-on is 197 of 250 in the source and 221 on each agent (194 before). The wayfinder role is 2150 on claude-code and 2162 on copilot-cli, of 3000.

**Evals**, `make eval AGENT=claude-code` (Opus 5.5, medium effort, cap $1.00 a scenario). The first full run passed 18 of 19. `wayfind` failed with "it changed files outside workstreams/: epics/epics.json, epics/lint-report/EPIC.md". The sample has no epics folder, but ws-wayfind's step 6 linked or created an epic unconditionally, whereas ws-plan does so only "if the project has an epics folder". The owner chose to make the step conditional, like ws-plan's (D019), and to leave the check as it is. After `ws adapt`, `wayfind` and `plan-epic` were re-run and both passed.

| Scenario | Time | Cost |
|---|---|---|
| full | 65.6s | $0.78 |
| chain | 18.6s | $0.22 |
| scope | 24.4s | $0.26 |
| verify | 18.1s | $0.23 |
| tracking | 40.3s | $0.32 |
| done | 23.4s | $0.25 |
| resume | 15.7s | $0.21 |
| leftover | 24.0s | $0.25 |
| text | 20.7s | $0.23 |
| hook | 10.8s | $0.16 |
| plan | 72.9s | $0.48 |
| cases | 35.4s | $0.33 |
| plan-cases | 63.5s | $0.45 |
| plan-epic | 74.9s | $0.48 |
| wayfind (failed) | 82.9s | $0.58 |
| epic | 20.4s | $0.21 |
| epic-fill | 32.1s | $0.26 |
| feature | 36.8s | $0.29 |
| feature-fill | 34.5s | $0.28 |
| **full run** | | **$6.27** |
| wayfind, re-run after D019 | 52.7s | $0.38 |
| plan-epic, re-run after D019 | 74.6s | $0.54 |
| **total** | | **$7.19** |

`plan` and `plan-epic` still pass with seven descriptions always loaded, and `epic` and `feature` still pick their own skill.

## Left open

- **Copilot evals were not run** (owner's D009): they need the owner's separate OK on spend. Copilot's install checks clean and its always-on load is 221 of 250, but no real Copilot run has picked ws-wayfind or asked a round one question a call.
- **No surface launches ws-wayfind** or shows tickets differently from tasks. The pane, web UI and IDE plugins see a map as a workstream.
- **`ws status` and `ws list` don't print the tier**, so a coordinator learns a workstream is a map from the registry or the PLAN, or from ws-run's pointer.
- **Fog graduation is weakly prompted.** In step 3 a ticket's answer settled a fog patch, and the agent only recorded that once asked.
- **This repo's spec.** The filled text for `core/wayfinding` is proposed in WF-08's evidence. The coordinator applies it on `main` at close, on the owner's yes, then closes with `--done core/wayfinding`.
