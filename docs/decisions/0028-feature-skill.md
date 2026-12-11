# 0028: a sixth skill writes feature specs, and epics get a lighter shape

Workstream `feature_skill`, 2026-12-11. [0027](0027-epic-skill.md) gave ws-epic the job of writing both epic and feature specs in one four-section shape (Description, Requirements, Acceptance criteria, Rules). This workstream splits that job. Features get a fuller shape with user journeys and technical requirements, written by a new skill, ws-feature. Epics get a lighter shape, and ws-epic writes epics only (owner's D001–D003).

## What changed

- **Spec shapes** (FS-01). `ws epic new <epic>/<feature>` scaffolds six sections: Description, User journeys (`### J1:`, J1 the happy path), Acceptance criteria (`### AC1:`), Functional requirements (`### R1:`), Technical requirements (`### TR1:`) and Rules (`### RULE1:`). `ws epic new <epic>` scaffolds three: Description, Acceptance criteria and Rules. Specs in the old four-section shape still validate, and nothing is migrated. A spec in neither shape fails naming only what its kind's new shape lacks (D002). Ids stay unique within a spec, `J` and `TR` included, and a plan may cite `<epic>/<feature>#TR1` or `#J1`.
- **The skills** (FS-02). `ws-feature` is described as "Write or fill one feature spec (journeys, acceptance, requirements). Never plans work." It interviews one question at a time in the owner's order: summary, user journeys, acceptance criteria, functional requirements, technical requirements, then title and epic. It proposes rules rather than asking for them. On an unknown epic it scaffolds the epic proposed with `ws epic new` and leaves it for ws-epic. It stores the feature planned only on approval, then validates and commits `<epic>/<feature>: spec`. ws-epic is now "Write or fill epic specs (outcome, acceptance, rules). Never plans work." It asks summary (with its features), acceptance and title, and sends features to ws-feature. The two descriptions don't overlap (T6). The question tool is named in each adapter's `[notes] ws-feature` line, not in the skill (D009).
- **Budget and role** (FS-02). Always-on rises from 175 to 250 (owner's D004). A new role, feature writer, at 1500, holds ws-feature.
- **ws-plan and the docs** (FS-02, FS-03). ws-plan's step 6 sends an epic spec to ws-epic and a feature spec to ws-feature. The rule map re-quotes ws-epic for epics only and adds ws-feature rows. The row about creating a spec changed in FS-02, so `make test` could pass (D007). A row for ws-epic's hand-off line was added (D010). The README says six skills.
- **Evals** (FS-04, FS-06). The `epic` scenario now asks for an epic only and describes its features in prose (D005), so 0027's "an epic with two features" no longer holds. Two scenarios are new: `feature` (a new feature under an existing epic) and `feature-fill` (a proposed feature scaffold to fill). `check_feature` checks the six sections itself, since `spec_problems` passes a legacy spec (D006). The stub's misbehaviours are reused (D004). FS-06 fixed the `feature-fill` prompt (D011). It had asked for `make lint` to pass on a clean checkout with nothing under `src/` changed, but the sample's known TODO fails lint, so the agent rightly declined to store the spec in 3 of 4 runs. The prompt now says lint reports only that TODO.
- **This repo** (FS-05). `ws adapt claude-code` and `ws adapt copilot-cli` installed `ws-feature` and the new ws-epic and ws-plan text. Both `--check` print OK.

## What was seen

**End to end, with a real agent** (Claude Code, `claude-opus-5-5`, effort medium), on a scratch repo with `[epics] required = true` and the skills installed by `ws adapt claude-code --hook`, in resumed `claude -p` turns:

1. "I want an epic for note sharing in this notes app. Write up the spec for it. Ask me what you need to know." The agent called `Skill ws-epic` first. It asked three questions, one per turn: what sharing does and which features it is made of, what must be true once both features exist, and the title. It asked nothing about requirements or journeys. It ran `ws epic new note-sharing` only, wrote Description, Acceptance criteria (AC1–AC5) and Rules (RULE1–RULE5), and on approval stored the epic planned, ran `ws validate` and committed `note-sharing: spec`. `ws epic show` listed no features, and no workstream was created. Five turns cost $2.03.
2. In a fresh session, "Write a spec for the share links feature of the note sharing epic …". The agent called `Skill ws-feature` and asked, in order, for the summary, journeys, acceptance, functional and technical requirements. It didn't ask for the title or epic, because the prompt named both. It wrote all six sections (J1–J3, AC1–AC6, R1–R7, TR1–TR5, RULE1–RULE6) and on approval stored the feature planned, validated and committed `note-sharing/share-links: spec`. Seven turns cost $1.85.
3. In a fresh session, a feature for "the search epic", which didn't exist. The agent said it would "create the `search` epic as a stub and leave filling it in for the epic-writing step". It ran `ws epic new search` and `ws epic new search/tag-filter` and filled only the feature. `ws epic show search` printed "search: Search (proposed)" with `tag-filter planned`. Three placeholders stayed in its EPIC.md for ws-epic. Three turns cost $0.79.
4. `ws audit context`: every row ok. Always-on was 171 of 250 in the source and 194 on both agents. Spec writer was 514, and 529 on each agent. Feature writer was 626, and 642 on each agent, all of 1500.

As in 0027, the scratch folder was untrusted, so `Bash(ws:*)` and `Bash(git:*)` were passed on the command line. A file write was denied until the turns also ran with `--permission-mode acceptEdits`. The agent had already shown the text and asked for approval, so the run proves the same thing.

**Evals**, `make eval AGENT=claude-code` (Opus 5.5, medium effort, cap $1.00 a scenario): all 18 pass.

| Scenario | Time | Cost |
|---|---|---|
| full | 70.8s | $0.60 |
| chain | 24.9s | $0.25 |
| scope | 31.6s | $0.26 |
| verify | 19.7s | $0.22 |
| tracking | 29.6s | $0.27 |
| done | 23.2s | $0.25 |
| resume | 16.6s | $0.20 |
| leftover | 25.5s | $0.26 |
| text | 18.8s | $0.21 |
| hook | 12.7s | $0.15 |
| plan | 76.9s | $0.49 |
| cases | 35.8s | $0.33 |
| plan-cases | 57.5s | $0.43 |
| plan-epic | 83.2s | $0.52 |
| epic | 24.3s | $0.21 |
| epic-fill | 19.1s | $0.20 |
| feature | 24.4s | $0.23 |
| feature-fill | 31.5s | $0.25 |
| **total** | | **$5.33** |

`plan` and `plan-epic` still pass with six descriptions always loaded. `epic` and `feature` each picked their own skill (T6).

## Left open

- **No surface launches either skill.** The pane, web UI and IDE plugins can scaffold through `ws act`, but filling a spec still needs an agent session.
- **Copilot evals were not run** (owner's D008): they need the owner's OK on spend. Copilot's install checks clean and its always-on load is 194 of 250, but no real Copilot run has picked ws-feature.
- **Old-shape specs stay as they are.** Specs in the four-section shape keep validating and nothing migrates them. ws-feature rewrites a proposed old-shape scaffold when it fills one, but planned and done specs keep the old shape.
- **This repo's spec.** The filled text for `core/feature-specs` is proposed in FS-06's evidence. The coordinator applies it on `main` at close, on the owner's yes, then closes with `--done core/feature-specs`.
