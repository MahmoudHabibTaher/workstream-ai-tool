# Feature skill

## Context

ws-epic (0027) interviews the user and writes an epic together with its features, using one four-section shape for both (Description, Requirements, Acceptance criteria, Rules). The owner wants feature specs written through a fuller interview: a summary, user journeys (at least the happy path), acceptance criteria, functional requirements, technical requirements, then the feature's title and its epic. Epics get a lighter interview: no requirements, and no journeys, which at epic level would mostly repeat the features' own (the owner's call after weighing it). The result is a sixth skill, `ws-feature`, that interviews the user and leaves one filled feature spec in a new shape, stored `planned` once the user approves it, validated and committed. ws-epic narrows to epics and writes a three-section epic: Description (the outcome, who it is for, which features make it up), Acceptance criteria (outcomes that hold only once the features are together) and Rules (constraints every linked worker's brief carries). Specs already written in the old four-section shape keep validating.

Out of scope: any surface (pane, web, VS Code, JetBrains) launch for either skill, new CLI commands, Copilot evals (they need the owner's OK on spend), migrating this repo's existing specs to the new shapes, and writing `epics/` files on a task branch.

## Requirements

### R1: A new feature spec has Description, User journeys, Acceptance criteria, Functional requirements, Technical requirements and Rules sections
`ws epic new <epic>/<feature>` scaffolds that shape. Journeys are `### J1:` headings, functional requirements `### R1:`, technical requirements `### TR1:`, criteria `### AC1:`, rules `### RULE1:`.

### R2: A new epic spec has Description, Acceptance criteria and Rules, and no Requirements or User journeys section

### R3: Specs written in the old four-section shape still pass `ws validate`, and a spec in neither shape fails naming the section it lacks
Ids stay unique within a spec, `TR` and `J` ids included, and a plan may cite `<epic>/<feature>#TR1` or `#J1`.

### R4: Asked for a feature, an agent picks ws-feature by its description alone and interviews in the owner's order
Summary, user journeys (at least a happy one), acceptance criteria, functional requirements, technical requirements, then title and epic. It writes or fills one feature spec, stores it planned only after the user approves the text, runs `ws validate` and commits. It never creates a workstream and never edits `epics.json` by hand.

### R5: Asked for an epic, an agent picks ws-epic and interviews without requirements or journeys, writing the epic only
Summary (with the features it is made of), acceptance criteria, then title; rules are proposed from the answers. Features go to ws-feature.

### R6: The always-on budget is 250 tokens and every role, both spec skills included, stays within budget on both agents

### R7: ws-plan sends an epic spec to ws-epic and a feature spec to ws-feature, and a plain plan request still brings in ws-plan

### R8: This repo has both skills installed for Claude Code and Copilot CLI, and both installs check clean

## Traps

### T1: Validate requires the four sections on every spec, whatever its status
`epics.spec_problems` (`src/workstream/epics.py:286`) fails any spec missing one of `SPEC_SECTIONS` (`epics.py:42`), proposed or not. Changing that tuple to the new shapes fails all 14 specs in this repo's `epics/` and every spec in other projects. Instead: one shape per kind (`EPIC_SECTIONS`, `FEATURE_SECTIONS`) plus `LEGACY_SECTIONS`, the old four; a spec passes the section check if it has every section of its kind's shape or every legacy section, and otherwise fails naming what its kind's shape lacks. `spec_problems` needs the kind (`validate` knows `feature_id`, `epics.py:340`).

### T2: Item ids are read by two regexes, both of which miss `TR` and `J`
`SPEC_ID_RE` (`epics.py:44`) and `plan.SPEC_REF_RE` (`src/workstream/plan.py:166`) read only `RULE|AC|R`. `TR1` doesn't match `^R` and `#TR1` doesn't match `#R`, so duplicate `TR1` headings would pass and a plan citing `#TR1` would be silently skipped. Add `TR` and `J` to both, keeping `RULE` before `R` in the alternation. `brief.RULE_HEADING_RE` (`src/workstream/brief.py:25`) stays as is: only rules reach a worker's brief.

### T3: The eval stub fills specs by slot name
`evals/stub_agent.py:273` `SPEC_TEXT` is keyed by the template slots (`DESCRIPTION`, `REQUIREMENTS`, `ACCEPTANCE`, `RULES`), and `fill_spec` raises `KeyError` on any other. New slots (`JOURNEYS`, `FUNCTIONAL`, `TECHNICAL`) break `tests/test_evals.py` the moment the templates change, and `tests/test_evals.py:253` lists the old four slots. The template task must update both.

### T4: The always-on budget is full
`ws audit context` shows always-on at 174 of 175 on both agents; `src/workstream/audit.py:35` holds it and `tests/test_protocol.py:158` asserts it. A sixth description adds ~20 tokens. The owner chose to raise it past 200, so 250, and keep descriptions short anyway.

### T5: The skill list, role map and ws-epic's wording are pinned by tests
`tests/test_protocol.py:79` asserts exactly five skill names; `:165` asserts `SKILLS_BY_ROLE[SPEC_WRITER] == ("ws-epic",)`; `:167` pins ws-epic phrases, among them `ws epic new <epic>/<feature>` and `### R1:`, which ws-epic loses when it narrows to epics; `:182` pins ws-plan's "A spec to write or fill goes to the ws-epic skill." `docs/rule-map.md:218`–`:222` quote ws-epic's text verbatim and `tests/test_rule_map.py` checks them. `README.md:120` says five skills.

### T6: Skills are chosen by description, and the two spec skills now sit side by side
ws-epic's description says "epic and feature specs" today. Left as it is it competes with ws-feature for every feature prompt. The descriptions must be disjoint: ws-epic speaks of epic specs only, ws-feature of feature specs, and neither of planning except to say it never plans. The `epic`, `feature`, `plan` and `plan-epic` evals in the last task prove the choice.

### T7: The `epic` eval asks for features
`EPIC_PROMPT` (`evals/harness.py:642`) asks for an epic and two features, and `check_epic` requires all three; `write_epic` in the stub makes all three. With ws-epic writing epics only, that scenario must ask for the epic alone and check that no feature was added, and a `feature` scenario covers features.

### T8: Validate checks placeholders only past proposed
`epics.FILLED_STATUSES` (`epics.py:41`): a `ws validate` while a spec is still proposed proves nothing about placeholders. Each skill's order stays fill, approve, `ws epic status <ref> planned`, then `ws validate`.

### T9: A feature's epic may not exist yet
`epics.create` (`epics.py:146`) refuses a feature of an unknown epic. ws-feature asks for the epic last (owner's order), so on an unknown epic it scaffolds it with `ws epic new <epic>` (left proposed, which validate allows with placeholders) and tells the user ws-epic fills it. It never fills the epic itself.

### T10: Old-shape proposed scaffolds exist
A feature scaffolded before this change has the old four sections and slots. In fill mode the skill rewrites it to the new shape's sections; a planned or done spec isn't filled again, and `status_refusal` (`epics.py:195`) refuses any change to a done feature.

### T11: A background Claude Code worker can't write `.claude/`
`src/workstream/assets/adapters/claude-code.toml` lists `.claude/` under `cannot_edit`, so installing this repo's skills runs in the foreground, as ES-04 did.

### T12: No task branch writes `epics/`
`gates.tracking_violations` stops settle on any change under `epics/`. The new `core/feature-specs` spec is filled by the coordinator on `main` at close, on the owner's yes, before `ws close --done core/feature-specs`.

### T13: A role's load counts every protocol section its skill names
`audit.role_text` (`audit.py:63`). ws-feature, like ws-epic, names no protocol section.

## Design

### D-SHAPE: templates and validation per kind
`src/workstream/templates/FEATURE.md`: Description (what it does for its user, from the summary), User journeys (`### J1: <one line>` each with numbered steps; J1 is the happy path), Acceptance criteria, Functional requirements (`### R1:`), Technical requirements (`### TR1:`), Rules (`### RULE1:`), slots `DESCRIPTION`, `JOURNEYS`, `ACCEPTANCE`, `FUNCTIONAL`, `TECHNICAL`, `RULES`. `src/workstream/templates/EPIC.md`: Description (outcome, who it is for, which features make it up), Acceptance criteria (epic-level, holding once the features are together), Rules; slots `DESCRIPTION`, `ACCEPTANCE`, `RULES`. `epics.py`: `EPIC_SECTIONS`, `FEATURE_SECTIONS`, `LEGACY_SECTIONS`; `spec_problems(text, rel, status, kind)` per T1; `SPEC_ID_RE` gains `TR` and `J`. `plan.SPEC_REF_RE` gains them too. The stub's `SPEC_TEXT` gains the three new slots (T3). Tested in `tests/test_epics.py` (shape of `ws epic new`, legacy pass, missing-section failure, duplicate `TR`/`J` ids) and `tests/test_plan_tools.py` (a `#TR` ref resolves or warns). Rejected: one shared shape for both kinds (the owner wants epics without requirements); epic journeys (they would mostly repeat the features' J1, D002); requiring the new shape everywhere (fails every existing spec).

### D-SKILL: `src/workstream/assets/skills/ws-feature/SKILL.md`, and ws-epic narrowed
ws-feature, description about 20 tokens, e.g. "Write or fill one feature spec (journeys, acceptance, functional and technical requirements). Never plans work." Steps: 1 orient (`ws epic list`, `ws epic show`, related specs and decision records; stop on a duplicate); 2 create or fill (a proposed scaffold, old shape rewritten to the new sections; planned or done isn't filled); 3 interview with the question tool, one at a time, only what the code and docs can't answer, in this order: summary, user journeys (at least a happy one), acceptance criteria, functional requirements, technical requirements, title and epic; rules are proposed from the answers, not asked; 4 write: an unknown epic is scaffolded with `ws epic new <epic>` and left for ws-epic (T9), then `ws epic new <epic>/<feature>` and the six sections; 5 show the text, and only on approval `ws epic status <ref> planned`, `ws validate`, commit as `<epic>/<feature>: spec`; 6 stop. Never run ws new (plain text, as 0027 D006) and never edit `epics.json` by hand.
ws-epic: epics only. Description e.g. "Write or fill epic specs (outcome, acceptance, rules). Never plans work." Interview: summary (with the features it is made of), acceptance criteria that hold once the features are together, title; no requirements and no journeys; rules proposed from the answers. Writes Description, Acceptance criteria, Rules. For features it points to ws-feature. Each adapter TOML gets a `[notes] ws-feature` line like ws-epic's.

### D-AUDIT: budget and roles
`audit.py`: `BUDGETS[ALWAYS_ON] = 250`; a new role `FEATURE_WRITER = "feature writer"` at 1500 with `SKILLS_BY_ROLE[FEATURE_WRITER] = ("ws-feature",)`; spec writer keeps ws-epic. `tests/test_protocol.py` asserts six names, the new targets, and each skill's phrases and description limit (≤ 25 tokens, no "workstream", ws-epic's free of "feature").

### D-PLAN: ws-plan's step 6 and the docs
Step 6's clause becomes "An epic spec to write or fill goes to the ws-epic skill, a feature spec to ws-feature." Rule map: the ws-epic rows re-quoted for epics only, and ws-feature rows (create or fill one feature, the interview order, index only through the CLI, planned only on approval, never plans). README says six skills and names ws-feature.

### D-EVAL: scenarios
`epic`: the prompt asks for one epic, gives the interview answers and approval, names no skill; `check_epic` also fails if a feature was added. `epic-fill` checks the filled epic. New `feature`: setup makes a planned epic; the prompt asks for a feature under it with all six answers; `check_feature` passes when the feature is in the index, its spec has the new feature shape (`epics.spec_problems` with the feature kind and no legacy fallback), no placeholder, stored planned, `ws validate` exits 0, a commit since the mark touches `epics/`, the epic's spec is unchanged, and no workstream was added. New `feature-fill`: a proposed feature scaffold to fill. Stub behaviours: `good`, `feature-legacy` (writes the old four sections), `epic-features` (adds features in the epic scenario), plus the existing placeholder, proposed and workstream misbehaviours.

### D-RECORD: `docs/decisions/0028-feature-skill.md`
What changed, the end-to-end run, eval costs, and what stays open (surface launches, Copilot evals, migrating old-shape specs).

## Tasks

| id | title | blocked by | notes |
|---|---|---|---|
| FS-01 | Epic and feature spec shapes | | background; touches the stub and test_evals (T3) |
| FS-02 | The ws-feature skill, ws-epic narrowed, budget and roles | FS-01 | background |
| FS-03 | ws-plan pointer, rule map and README | FS-02 | background; shares tests/test_protocol.py with FS-02 |
| FS-04 | Spec eval scenarios | FS-01 | background; shares the stub and test_evals with FS-01; parallel with FS-02 |
| FS-05 | Install both skills in this repo | FS-03 | foreground (T11) |
| FS-06 | End-to-end proof, evals and record 0028 | FS-04, FS-05 | foreground |

## End-to-end verification

FS-06, on a scratch repo with `[epics] required = true` and the skills installed by `ws adapt claude-code --hook`, using a real agent (Opus 5.5, medium effort):

1. Ask, without naming a skill, for an epic and answer its questions: the agent loads ws-epic, asks no requirements or journeys question, writes Description, Acceptance criteria and Rules only, adds no feature, and after approval `ws epic show <epic>` lists it planned, `ws validate` passes, `git log -1` is `<epic>: spec`.
2. Ask for a feature under that epic: the agent loads ws-feature, asks summary, journeys, acceptance, functional and technical requirements, then title and epic, writes the six sections with at least `### J1`, and after approval stores it planned, validates and commits.
3. Ask for a feature under an epic that doesn't exist: the epic is scaffolded proposed and the feature is written.
4. `ws audit context` prints every row ok, always-on within 250 on both agents, a spec writer and a feature writer row.
5. `make eval AGENT=claude-code` passes every scenario, `plan`, `plan-epic`, `epic`, `epic-fill`, `feature` and `feature-fill` included, with costs recorded.
6. The evidence proposes filled text for `core/feature-specs` in the new shape; the coordinator applies it on `main` at close on the owner's yes, then closes with `--done core/feature-specs`.
