# Feature specs

Feature `core/feature-specs` of epic `core`, written 2026-12-11. Its status lives in the index: `ws epic show core/feature-specs`. Only `ws close` marks it done.

**Summary:** A skill interviews the user and writes one feature spec with journeys, acceptance, functional and technical requirements; epics get a lighter shape.

## Description

Feature specs carry enough for a planner to work from: user journeys, acceptance criteria, functional and technical requirements, and the rules a workstream keeps. The ws-feature skill interviews the user one question at a time and writes one such spec, created with `ws epic new <epic>/<feature>` or filled from a proposed scaffold, and stores it planned only on the user's approval. Epics get a lighter shape (Description, Acceptance criteria, Rules) and stay ws-epic's. Specs in the old four-section shape keep validating. Built by feature_skill (0028).

## User journeys

### J1: Write a new feature under an existing epic
1. The user asks for a feature spec without naming a skill.
2. The agent loads ws-feature and asks the summary, user journeys, acceptance criteria, functional requirements and technical requirements, one at a time, then the title and epic if they're unknown.
3. It writes the six sections, proposes rules, and shows the text.
4. On approval it runs `ws epic status <ref> planned` and `ws validate`, and commits `<epic>/<feature>: spec`.

### J2: Fill a proposed feature scaffold
1. A feature was scaffolded earlier with `ws epic new` and is still proposed.
2. Asked to write it, the agent fills all six sections, rewriting an old-shape scaffold, and stores it the same way as J1.

### J3: A feature whose epic doesn't exist yet
1. The user asks for a feature under an unknown epic.
2. The agent scaffolds the epic with `ws epic new <epic>` and leaves it proposed for ws-epic.
3. It writes and stores the feature as in J1.

## Acceptance criteria

### AC1: `ws epic new <epic>/<feature>` scaffolds the six feature sections, and `ws epic new <epic>` the three epic sections

### AC2: A spec in the old four-section shape passes `ws validate`, and a spec in neither shape fails naming what its kind's shape lacks

### AC3: `make eval AGENT=claude-code` passes `epic`, `epic-fill`, `feature`, `feature-fill`, `plan` and `plan-epic`

### AC4: `ws audit context` prints always-on within 250 and a feature writer row within 1500 on both agents

## Functional requirements

### R1: Feature shape
A new feature spec has Description, User journeys (`### J1:`, J1 the happy path), Acceptance criteria (`### AC1:`), Functional requirements (`### R1:`), Technical requirements (`### TR1:`) and Rules (`### RULE1:`).

### R2: Epic shape
A new epic spec has Description, Acceptance criteria and Rules, and no Requirements or User journeys section.

### R3: The old shape keeps validating
Ids stay unique within a spec, `J` and `TR` included, and a plan may cite `<epic>/<feature>#TR1` or `#J1`.

### R4: ws-feature interviews in the owner's order and writes one feature
It stores the spec planned only after approval, validates and commits, never creates a workstream, and never edits `epics.json` by hand.

### R5: ws-epic writes epics only
It asks summary (with its features), acceptance and title, and sends features to ws-feature.

### R6: ws-plan points each spec kind to its skill

## Technical requirements

### TR1: Skills are chosen by description alone
The ws-epic and ws-feature descriptions are disjoint, each within 25 tokens, and neither speaks of planning except to say it never plans.

### TR2: The always-on budget is 250, and the feature writer role holds ws-feature at 1500

### TR3: Both agents' installs come from one source
`ws adapt claude-code` and `ws adapt copilot-cli` install ws-feature, and each `--check` prints OK.

## Rules

### RULE1: Only the CLI writes the epics index; a skill edits only spec text

### RULE2: A spec is stored planned only on the user's approval

### RULE3: A spec skill never plans work or creates a workstream
