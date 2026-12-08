# Epics and features

## Context

A workstream's `PLAN.md` is immutable and per workstream, so nothing in a repo says what the project as a whole has built, what is planned next, or where a given capability came from (`docs/spec-driven-gaps.md`, gap 1). This adds a project-level layer above workstreams: **Epics**, each with **Features**, each carrying a spec (title, description, requirements, acceptance criteria, rules) and a status. Workstreams are the task level: each one links to at least one epic (and usually the features it implements), and closing a workstream records which features it finished.

The outcome: `ws epic` creates and shows epics and features, the registry links workstreams to them, a project can require that link, `ws close` writes the record of what got implemented, workers see the rules of the epics they work under, and the snapshot carries the tree for UIs.

Out of scope: drawing epics in the pane, web UI, VS Code or JetBrains (a follow-up workstream reads the snapshot); a third spec level under features; moving workstream folders under epics; plan amendment (gap 5) and drift checks (gap 8); Copilot evals.

## Requirements

### R1: Epics and features are specs in the repo with an index `ws` keeps
`ws epic new <epic>` and `ws epic new <epic>/<feature>` scaffold a spec (`epics/<epic>/EPIC.md`, `epics/<epic>/<feature>.md`) with Description, Requirements (`### R1`), Acceptance criteria (`### AC1`) and Rules (`### RULE1`) sections, and add a row to `epics/epics.json`. `ws epic list` and `ws epic show <ref>` print the tree with status and linked workstreams. `ws validate` checks the index against the spec files.

### R2: Workstreams link to epics and features, and a project can require it
`ws new --epic E [--feature E/f]` and `ws link -w <ws> --epic E --feature E/f` record links on the registry row. With `[epics] required = true`, `ws new` without `--epic` is refused and `ws validate` reports every workstream row without one. Projects without the section behave as today.

### R3: Status is set where it is a plan, derived where it is a fact
A feature's stored status is proposed, planned, done or dropped; it shows as active while a linked workstream is open. Only closing a workstream marks a feature done. An epic's status is derived from its features (an epic with none is set by hand, and done is refused while a linked workstream is open).

### R4: Closing a workstream records what it implemented
`ws close` refuses until every linked feature is named with `--done E/f` or `--leave-open E/f`. It marks the done ones done, and the registry row's close record lists both, so `ws epic show` can say which workstream implemented each feature.

### R5: Workers can't rewrite specs, and see the rules they work under
The epics folder is tracking state: the edit hook denies it, settle's tracking gate stops a branch that changes it, and the snapshot counts it. A worker's brief lists the rule headings of its workstream's epics and features with the spec paths. Plan requirements may cite `E/f#R2`, and seed warns when that doesn't resolve or the workstream isn't linked to that feature.

### R6: The tree is in the snapshot without breaking UIs
`ws snapshot` gains an `epics` key with derived status and links, and `revisions.epics`; `snapshotVersion` stays 1 and the published schema matches.

### R7: The rules are written down and hold for a real agent
Protocol, skills, rule map and README describe epics; a Claude Code eval shows a planning agent links its workstream to an epic when the project requires it; this repo's 21 workstreams are placed in epics at close.

## Traps

### T1: An unknown config section is an error
`src/workstream/config.py:68` `SECTIONS` refuses `[epics]` until it is listed, and `parse_config` (`:167`) must type-check `dir` and `required`. `render_default` (`:264`) should write the section commented out, like `[gates]`, so `ws init` output tests change on purpose, and the module docstring example gains it.

### T2: Tracking state is known in three places, and none knows epics
`gates.tracking_violations` (`src/workstream/gates.py:53`), `snapshot.tracking_paths` (`src/workstream/snapshot.py:98`) and `hook._writer_of` (`src/workstream/hook.py:80`) each list only the registry and workstream folders. Add the epics folder to all three, or a worker can flip a feature to done on its branch and settle lands it.

### T3: This repo can't be backfilled from a task branch
Because of T2, a task that writes `epics/` fails settle's tracking gate, and turning `required = true` on before every row has an epic makes `ws validate` fail for 21 closed workstreams. So the last task proposes the epics, the mapping and the commands, proves them on a scratch copy of this repo, and the coordinator applies them on `main` at close (on the user's yes), then turns `required` on.

### T4: The snapshot schema is closed and UIs check the version
`schema/snapshot.schema.json` has `additionalProperties: false` at the top level (and on `revisions`); VS Code refuses any `snapshotVersion` but 1 (`ui/vscode/src/cli.ts:91`), as does JetBrains (`CliTest.kt:96`). Add `epics` and `revisions.epics` to the schema, keep the version at 1, and prove both UIs still load it.

### T5: Close records HEAD before the close commit, and commits nothing
`registry.close` (`src/workstream/registry.py:461`) stores `closed.commit` from HEAD. Don't copy a commit into the epics index: the feature record points at the workstream id, whose row already has the commit. The settlement check belongs in `close_plan` (`:444`), which `cmd_close` (`src/workstream/cli.py:248`) calls for `--dry-run` too, so a dry run names unsettled features.

### T6: Reconcile creates rows with no epics
`registry.reconcile` (`src/workstream/registry.py:387`) adds rows for unknown queues. It must keep doing so under `required`; `ws validate` reports the missing link and `ws link` fixes it.

### T7: The brief has a size budget
`brief.render` trims to `DEFAULT_MAX_CHARS` (`src/workstream/brief.py:19`, `:316`) via `_with_decisions` (`:367`), and D013 set a 4500-token brief budget. Rule bodies can be long: give one line per rule heading plus the spec path, never the spec, and test that a long rules section can't push the task text out.

### T8: Plan citations and spec citations are different checks
`plan.citation_warning` (`src/workstream/plan.py:151`) checks task `findings` against plan sections via `find_section` (`:87`). `E/f#R2` refs live in plan requirement text, not `findings`; check them in a separate function reusing `find_section` on the spec file, and warn rather than refuse (gap 3 precedent, 0021).

### T9: The registry schema is open, so new fields pass silently
`schema/registry.schema.json`'s `workstream` def has no `additionalProperties`, so `epics`, `features` and `closed.features` would never be checked. Add them with types; `closed` *is* closed (`additionalProperties: false`), so without the schema change a closed row fails `tests/test_schema.py`.

### T10: Skill changes need regeneration, the rule map and a real eval
Skills under `src/workstream/assets/skills/` are copied into `.claude/` and `.github/` by `ws adapt`, which `make audit` checks. `tests/test_rule_map.py` needs each `skill`/`protocol` row to quote text that exists. Real agents find what scripted tests don't (0008), so the last task reruns `make eval AGENT=claude-code`.

## Design

### D-STORE: An index file plus one Markdown spec each
New `src/workstream/epics.py`. Config `[epics] dir = "epics"`, `required = false`. Index `epics/epics.json` (`schema/epics.schema.json`): `{schemaVersion: 1, updated, epics: [{id, title, summary, status, created, features: [{id, title, summary, status, created}]}]}`. Ids use the workstream id rule (`registry.ID_RE`); a feature ref is `<epic>/<feature>`. Specs are `epics/<epic>/EPIC.md` and `epics/<epic>/<feature>.md`, from new templates `templates/EPIC.md` and `templates/FEATURE.md`, parsed with `plan.sections` / `plan.find_section`. Validation: every row has its file, every file a row, required sections present, `R`/`AC`/`RULE` ids unique per spec, no template placeholder left once status is past proposed. Rejected: SQLite (unreadable diffs), JSON-only (prose in JSON), front-matter status in the Markdown (people edit it, so status would drift). Tested in a new `tests/test_epics.py`, in the style of `tests/test_registry.py`.

### D-CLI: One noun, refs say the level
`ws epic new <ref> --title --summary`, `ws epic list [--all]`, `ws epic show <ref>`, `ws epic status <ref> proposed|planned|dropped|done` (`done` only for an epic with no features). `ws link -w <ws> [--epic E]... [--feature E/f]... [--remove]`; a feature link implies its epic. Rejected: separate `ws feature` commands (twice the parsers for the same verbs).

### D-LINK: Links live on the registry row
Registry rows gain `epics: []` and `features: []` (one home; the index never lists workstreams). `registry.create` takes `epics`/`features`, refuses unknown refs, and under `required` refuses none. `validate_entry` reports a missing link under `required` and an unknown ref always.

### D-STATUS: Stored plus derived, computed in one function
`epics.derived(index, registry_rows)` returns each epic's and feature's shown status: a feature is `active` while any linked row is open, else its stored status; an epic is `dropped` if stored so, `active` if any feature is active or any directly linked row open, `done` if it has features and all are done or dropped with one done, else its stored status. The CLI, `ws epic show` and the snapshot all call it.

### D-CLOSE: Close settles linked features
`ws close --done E/f --leave-open E/g` (repeatable). `close_plan` refuses while a linked feature is unnamed, or a named one isn't linked. `close` sets the done features' stored status to `done` and writes `closed.features: {done: [...], leftOpen: [...]}` on the row. `ws epic show` lists "Implemented by <ws> (<closed.commit>)" from those records. A row with no feature links closes as today.

### D-GUARD: The epics folder is tracking state
Add the configured epics dir to `gates.tracking_violations`, `snapshot.tracking_paths` and `hook._writer_of` (deny message: "epics are written by `ws epic` and `ws close`; spec text is edited on the integration branch"). `ws protocol files` gains rows for `epics.json` and the spec files.

### D-BRIEF: Rules in the brief, references in plans
`brief.render` adds a "Rules you work under" block: for each linked epic and feature, the `### RULEn:` heading lines and the spec path, placed before the decisions log so trimming takes decisions first and never the rules or task. `plan.spec_ref_warnings(project, ws, text)` warns at `ws seed` and `ws validate` for an `E/f#Rn` that doesn't resolve or whose feature the workstream isn't linked to.

### D-SNAP: Additive snapshot
`build_snapshot` adds `epics` (the index with derived status and each row's linked workstream ids) and `revisions.epics` (sha256 of the index, empty string without one). Schema updated; `SNAPSHOT_VERSION` stays 1.

## Tasks

| Id | Title | Blocked by | Notes |
|---|---|---|---|
| EP-01 | Epics index, specs and `ws epic` | | new `epics.py`; `config.py`, `cli.py` |
| EP-02 | Workstream links and the required rule | EP-01 | `registry.py`, `cli.py` |
| EP-03 | Derived status and close settlement | EP-02 | shares `registry.py`, `cli.py`, `epics.py` |
| EP-04 | Epics folder is tracking state | EP-01 | `gates.py`, `hook.py`, `snapshot.py` |
| EP-05 | Epics in the snapshot | EP-03, EP-04 | shares `snapshot.py` with EP-04; runs UI tests |
| EP-06 | Rules in the brief, spec refs in plans | EP-03 | `brief.py`, `plan.py` |
| EP-07 | Protocol, skills, rule map and README | EP-05, EP-06 | foreground: regenerates `.claude` and `.github` |
| EP-08 | Epic eval scenario | EP-02 | `evals/`, `tests/test_evals.py` |
| EP-09 | End-to-end proof, backfill proposal, evals and decision record | all | foreground; spends on evals |

EP-04 can run beside EP-02; EP-06 beside EP-05; EP-08 any time after EP-02.

## End-to-end verification

EP-09 runs each step with the real CLI on a scratch repo and quotes the output:

1. `ws init`, set `[epics] required = true`, `ws epic new core`, `ws epic new core/login`: specs and index written, `ws epic list` shows both proposed. `ws new w1 ...` without `--epic`: refused. With `--epic core --feature core/login`: created, and `ws epic show core/login` shows it active once a task starts.
2. A worker branch that edits `epics/core/login.md`: settle stops on the tracking gate. `ws brief` for a w1 task lists core/login's rule headings.
3. With the queue done, `ws close -w w1`: refused naming `core/login`. `ws close -w w1 --done core/login`: closes; `ws epic show core` shows core as done and login "Implemented by w1".
4. `ws snapshot` validates against the schema, has `epics` and `revisions.epics`, `snapshotVersion` 1.
5. The backfill: on a scratch copy of this repo, the proposed `ws epic new` / `ws link` commands run, `required = true` is set, and `ws validate` prints what it printed before, apart from the new epics. The coordinator applies the same commands on `main` at close, on the user's yes, links this `epics` workstream too, turns `required` on, and closes it with `--done` for the features it built: the new close rule's first real use.
6. `make eval AGENT=claude-code` passes every scenario, including the new epic one, on Opus 5.5 at medium effort, with the cost recorded.
7. `docs/decisions/0024-epics.md` records what changed, the backfill mapping, and what stays open (UI views, gaps 5 and 8).
