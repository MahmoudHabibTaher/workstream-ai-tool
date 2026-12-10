# Epic skill

## Context

`ws epic new` only scaffolds a spec full of template placeholders, and ws-plan creates epics as a side step before a workstream, so specs stay unwritten: this repo's three `EPIC.md` files still have every placeholder (0024, "Epic specs stay as scaffolded"). The outcome is a fifth skill, `ws-epic`, that interviews the user and leaves an epic and its features as filled specs, stored `planned` once the user approves the text, validated and committed. It also fills a spec that already exists as a proposed scaffold. It never plans or starts a workstream: that stays ws-plan's job.

Out of scope: any surface (pane, web, VS Code, JetBrains) launch for the skill, new CLI commands, Copilot evals (they need the owner's OK on spend), and writing this repo's `epics/` files on a task branch.

## Requirements

### R1: Asked to write a new epic, an agent picks ws-epic from its description alone and leaves the epic and its features as filled specs
All four sections filled, items as `### R1:`, `### AC1:`, `### RULE1:` headings, no placeholder left.

### R2: Asked to write the spec of an existing proposed epic or feature, it fills that scaffold the same way

### R3: Once the user approves the text, each spec it wrote is stored planned, `ws validate` passes, and it is committed
It never creates or starts a workstream and never edits `epics/epics.json` by hand.

### R4: The always-on budget is 175 tokens and every role, ws-epic's included, stays within budget on both agents

### R5: ws-plan points to ws-epic for writing a spec, and a plain plan request still brings in ws-plan

### R6: This repo has ws-epic installed for Claude Code and Copilot CLI, and both installs check clean

## Traps

### T1: The always-on budget is already full
`ws audit context` shows always-on at 149 of 150 on both agents; `src/workstream/audit.py:35` holds `BUDGETS[ALWAYS_ON] = 150` and `tests/test_protocol.py:~160` (`test_the_plans_targets_are_what_is_enforced`) asserts it. Every skill description is always on (`audit.always_on_text`, `adapt.always_on_text` at `src/workstream/adapt.py:113`), so a fifth one fails the audit. Raise it to 175 (D002) and keep ws-epic's description near 20 tokens.

### T2: The skill list is hard-coded
`tests/test_protocol.py:80` asserts exactly four skill names, and `README.md:120` says "the four skills". `protocol.skill_names()` (`src/workstream/protocol.py:47`) globs the folder, so the skill appears everywhere else on its own; update the test and the README.

### T3: Skills are chosen by description, and the plan evals say nothing about skills
The `plan` and `plan-epic` scenarios (`evals/harness.py:696`, `:702`) send a plain plan prompt; `plan-epic` runs in a project with an epic. A ws-epic description that talks about planning or workstreams can steal that prompt, and ws-plan's step 6 already names `ws epic new`, which can pull an epic request into ws-plan. Keep the descriptions disjoint: ws-epic speaks of specs and "never plans", ws-plan's description stays as is. The real-agent evals in the last task prove it.

### T4: Only the CLI writes the index
The edit hook refuses `epics/epics.json` (`src/workstream/hook.py:89`; rule-map rows "The index is written by the CLI" and "File edits to the index are refused; spec text isn't"). The skill creates rows with `ws epic new` and sets status with `ws epic status`, and edits only the `.md` spec text.

### T5: Validate checks placeholders only past proposed
`epics.spec_problems` (`src/workstream/epics.py:286`) fails placeholders only for `FILLED_STATUSES` (planned, done; `epics.py:41`). A `ws validate` run while specs are still proposed proves nothing about placeholders: the order must be fill, approve, `ws epic status <ref> planned`, then `ws validate`.

### T6: Status rules the skill must respect
`epics.status_refusal` (`epics.py:195`) refuses any change to a done feature, so fill mode only takes proposed specs. An epic with features shows its features' status (`epics.derived`, `epics.py:228`), so setting the epic planned is harmless but not what a viewer sees.

### T7: Spec item ids and brief size
`spec_problems` fails an item id used by two headings, and `SPEC_ID_RE` (`epics.py:44`) reads only `RULE`/`AC`/`R` plus digits at a heading's start. A worker's brief carries each linked spec's `RULEn` headings capped at 1,500 characters (0024 D030/D031), so rules should be one short line each.

### T8: A background Claude Code worker can't write `.claude/`
`src/workstream/assets/adapters/claude-code.toml` lists `.claude/` under `cannot_edit`, so reinstalling this repo's skills runs in the foreground, as EP-07 did.

### T9: No task branch writes `epics/`
`gates.tracking_violations` stops settle on any change under `epics/` (rule-map "No task branch changes the epics folder"). Filling this repo's three `EPIC.md` files and the new `core/spec-writing` spec is the coordinator's job on `main` at close, on the owner's yes. `core/spec-writing` must be filled and planned before `ws close --done core/spec-writing`, or validate fails a done spec with placeholders.

### T10: A role's load counts every protocol section its skill names
`audit.role_text` (`audit.py:63`) adds each `ws protocol <section>` a skill references. ws-epic needs no plan-shape or task-schema; naming them would inflate its role for nothing. `test_every_section_has_a_reader` needs no new section.

### T11: The rule map is tested against skill text
`tests/test_rule_map.py` checks each row's home exists; a `skill` row must quote ws-epic's text verbatim.

### T12: Eval scenarios have a scripted stub and tests of their own
`evals/stub_agent.py:228` scripts the plan scenarios, and `tests/test_evals.py:183`–`:207` test `plan-epic` with a well-behaved and a misbehaving stub. New scenarios follow that shape.

## Design

### D-SKILL: `src/workstream/assets/skills/ws-epic/SKILL.md`
Frontmatter description, about 20 tokens, e.g. "Write or fill epic and feature specs (requirements, acceptance, rules). Never plans or starts work." Steps: 1 orient (`ws epic list`, `ws epic show`, related specs and decision records; stop on a duplicate); 2 create or fill (a done or planned spec isn't filled); 3 interview, one question at a time, only what the code can't answer; 4 write: `ws epic new <epic>` and `ws epic new <epic>/<feature>` with title and summary, then the four sections with `### R1:`/`### AC1:`/`### RULE1:` headings, rules one line each; 5 show the text, and only on approval `ws epic status <ref> planned` for each, `ws validate`, commit as `<epic>: spec`; 6 stop: planning a workstream is ws-plan's. Says never to edit `epics.json` and never to run `ws new`. Each adapter TOML gets a `[notes] ws-epic` line: Claude Code "ask with the question tool", Copilot the same. References no protocol section.

### D-AUDIT: budget and role
`audit.py`: `BUDGETS[ALWAYS_ON] = 175`, a new role `SPEC_WRITER = "spec writer"` at 1500 with `SKILLS_BY_ROLE[SPEC_WRITER] = ("ws-epic",)`. Tests in `tests/test_protocol.py` assert the new targets and the five names. Rejected: trimming the four descriptions (risks triggering), folding into ws-plan (owner's D002).

### D-PLAN: ws-plan's step 6 and the docs
ws-plan step 6 keeps `ws epic new` for a quick link and adds one clause: a spec to write or fill goes to the ws-epic skill. Rule map gains ws-epic rows under "Epics and features" (create or fill, CLI-only index, planned only on approval, never plans). README says five skills and names ws-epic.

### D-EVAL: two scenarios
`epic`: a project with `[epics]` and no epic; the prompt asks for an epic with two features and gives the answers and approval, and names no skill. `epic-fill`: setup scaffolds a proposed epic with placeholders; the prompt asks to write its spec. `check_epic` passes when the epic and its features exist in the index, each spec has no placeholder and is stored planned, `ws validate` exits 0, a commit since the mark touches `epics/`, and no workstream was added to the registry. Stub behaviours: well-behaved, leaves a placeholder, creates a workstream, leaves specs proposed.

### D-RECORD: `docs/decisions/0027-epic-skill.md`
What changed, the end-to-end run, eval costs, and what stays open (surface launches, Copilot evals).

## Tasks

| id | title | blocked by | notes |
|---|---|---|---|
| ES-01 | The ws-epic skill, its budget and role | | background |
| ES-02 | ws-plan pointer, rule map and README | ES-01 | background; shares tests/test_protocol.py with ES-01 |
| ES-03 | Epic eval scenarios | | background, parallel with ES-01 |
| ES-04 | Install ws-epic in this repo | ES-02 | foreground (T8) |
| ES-05 | End-to-end proof, evals and record 0027 | ES-03, ES-04 | foreground |

## End-to-end verification

ES-05, on a scratch repo with `[epics] required = true`, using the installed skill through a real agent:

1. Ask, without naming a skill, for an epic with two features and answer its questions; the agent loads ws-epic, runs `ws epic new` three times, fills all three specs, and after approval `ws epic show <epic>` lists them planned, `ws validate` passes and `git log -1` is `<epic>: spec`. `ws list --all` shows no new workstream.
2. Scaffold `ws epic new other --title ... --summary ...`, ask for its spec; the agent fills it and stores it planned.
3. `ws audit context` prints every row ok, always-on under 175 on both agents and a spec writer row.
4. `make eval AGENT=claude-code` passes every scenario, `plan`, `plan-epic`, `epic` and `epic-fill` included, on Opus 5.5 at medium effort, with costs recorded.
5. The evidence proposes the filled text for this repo's `core`, `agents` and `views` EPIC.md files and for `core/spec-writing`; the coordinator applies them on `main` at close on the owner's yes, then closes with `--done core/spec-writing`.
