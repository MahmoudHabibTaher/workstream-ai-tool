# Decisions: Epics and features

Settled judgment calls, closed unless new evidence shows up. Append, never rewrite. To reverse an entry, add one that supersedes it.

Entry shape: `## Dnnn (YYYY-MM-DD, <who>): <the call>`, then the reason and the rejected alternative, ending **Closed.** or **Open.**

---

## D001 (2026-12-08, user): scope approved

Hierarchy: Epic -> Feature only. A workstream's own tasks are the task level; no third spec level, so "task" keeps one meaning.
Storage: one Markdown spec per epic and feature (fixed sections, ### R1 / ### AC1 / ### RULE1) plus a JSON index ws writes (epics/epics.json). SQLite and JSON-only were ruled out.
Linkage: by reference on the registry row; folders stay where they are. A project turns the rule on with [epics] required = true; projects without it behave as today. This repo's 21 workstreams are backfilled into epics, not grandfathered.
Status: stored (proposed, planned, done, dropped) plus derived (active while a linked workstream is open; epic from its features). Only ws close marks a feature done.
UI scope: CLI and snapshot only. Pane, web, VS Code and JetBrains views are a follow-up workstream.
On close: ws close records which linked features a workstream finished, and refuses until each linked feature is named done or left open.

Approved by habib on 2026-12-08. **Closed.**

## D002 (2026-12-08, EP-01): Template placeholders fail `ws validate` only for planned and done specs

"Past proposed" is read as planned or done: a dropped spec is no promise, so an unfilled stub that was dropped stays valid.
Rejected: treating dropped as past proposed, which would make people fill in a spec they abandoned. **Closed.**

## D003 (2026-12-08, EP-01): `ws epic status <ref> planned` on a spec with placeholders succeeds and warns

C4 sets a freshly scaffolded feature to planned and expects success, so the command prints a warning that `ws validate` will fail until the placeholders are filled, and `ws validate` is the check.
Rejected: refusing planned until the spec is filled, which would contradict C4 as written. **Closed.**

## D004 (2026-12-08, EP-01): The epics check runs inside `registry.validate_all`, whenever the epics folder exists

So `ws validate` (without -w) and `ws doctor` both see it. `ws validate -w <ws>` checks only that workstream, as before. A project with no epics folder gets no epics check at all, whatever its config says, which is what keeps C7's output unchanged.
Rejected: calling it only from `cmd_validate`, which would leave `ws doctor` blind to a broken index. **Closed.**

## D005 (2026-12-08, EP-01): `ws epic list` hides done and dropped rows unless `--all`, like `ws list`

An epic that is done or dropped still shows if it has an open feature.
Rejected: listing everything by default. **Closed.**

## D006 (2026-12-08, EP-01): A feature can't have the id `epic`

On a case-insensitive filesystem `epics/<e>/epic.md` is the epic's `EPIC.md`, so `ws epic new core/epic` is refused.
Rejected: allowing it and letting the feature overwrite the epic's spec on macOS. **Closed.**

## D007 (2026-12-08, EP-01): Linked workstreams are read from registry rows' `epics` and `features` lists

`ws epic list` and `ws epic show` print them, but nothing writes those lists until EP-02 adds `ws link` and `ws new --epic`, so for now they always show none.
Rejected: leaving links out of list and show until EP-02, which would mean EP-02 changes the output format too. **Closed.**

## D008 (2026-12-08, EP-01): A done feature can be set back to proposed, planned or dropped by hand

`ws epic status` refuses only setting done. Moving a feature away from done is allowed, which can leave a close record (EP-03's `closed.features`) naming a feature that is no longer done.
Rejected: refusing every change to a done feature, since EP-03 owns what close records and may want to decide this with it. **Open.**

## D009 (2026-12-08, user): A done feature's status can't be changed by hand: ws epic status refuses any change to a done feature, and only ws close changes it

Closes: D008.

Changes: EP-03.

Only ws close can mark a feature done, so only it can move one away from done; otherwise a close record (closed.features) could name a feature that is no longer done. Rejected: allowing it with a warning, and leaving it open for EP-03 to decide. **Closed.**

## D010 (2026-12-08, EP-02): Removing an epic link also removes that epic's feature links

`ws link -w <ws> --epic core --remove` drops `core/*` from `features` too and prints each ref it took away, because a feature link implies its epic and a row with a feature but not its epic is what `ws validate` reports.
Rejected: refusing until the features are removed first (two commands for one intent), and leaving the features (a row validate then fails). **Closed.**

## D011 (2026-12-08, EP-02): Removing needs the row to hold the link, not the index to know the ref

`ws link --remove` refuses a ref the row doesn't hold (catches typos) but doesn't check it against `epics.json`, so a link to an epic or feature since deleted from the index can still be removed. Adding always checks the index.
Rejected: checking the index on remove too, which would leave a stale link unremovable except by hand-editing the registry. **Closed.**

## D012 (2026-12-08, EP-02): Under required, `ws link --remove` refuses to take away a row's last epic

Same rule as `ws new`: a row linked to an epic can't be made unlinked. To move a workstream to another epic, link the new one first.
Rejected: allowing it and letting `ws validate` report the row. **Closed.**

## D013 (2026-12-08, EP-02): Under required, a `--feature` alone satisfies `ws new`

A feature link implies its epic, so `ws new w --feature core/login` records `epics: [core]` and passes. The refusal message names both flags.
Rejected: insisting on an explicit `--epic`. **Closed.**

## D014 (2026-12-08, EP-02): `ws link` works on a workstream of any status

Closed rows can be linked, since D001 backfills this repo's existing (mostly done) workstreams into epics. Whether a link added after close should interact with `closed.features` is EP-03's call.
Rejected: refusing links on done or abandoned rows, which would block the backfill. **Closed.**

## D015 (2026-12-08, EP-02): `closed.features` is left out of `registry.schema.json` here

EP-03 writes `closed.features` (with the shape `{done: [...], leftOpen: [...]}` from the plan) and lists `schema/registry.schema.json` in its files, so it adds that property with the code that writes it. This task adds only `epics` and `features` (typed arrays of strings with the id patterns). T9 names all three.
Rejected: adding `closed.features` now, ahead of the code and tests that define it. **Closed.**

## D016 (2026-12-08, EP-02): `ws validate` checks every row's links, at any status

Unknown refs, a feature without its epic, and a non-list field are errors on any row; under required, so is a row with no epic, including done and abandoned rows ("every workstream row" in R2). `ws validate -w <ws>` checks that row's links too.
Rejected: skipping closed rows, which would let the backfill leave them unlinked. **Closed.**

## D017 (2026-12-08, EP-04): The hook denies every file under the epics folder, on any branch

D-GUARD adds the epics folder to `hook._writer_of` with no exception, so a coordinator agent on the integration branch is denied too when it edits spec text with a file tool (it can still edit with the shell, which the hook doesn't see, and a human editor isn't hooked at all). That is the same as the registry today. The deny message tells it spec text is edited on the integration branch, which on the integration branch reads oddly.
Rejected: allowing spec `.md` files (not `epics.json`) when the checkout is on the integration branch, which would fit the message better but adds a git call to every hook run and goes past what D-GUARD says. **Open.**

## D018 (2026-12-08, EP-04): `tracking_violations` takes the epics folder as an optional last argument

`settle_gates` and `ready_gates` pass `gates.epics_rel(project)`, so settle, `ws ready`, `ws evidence check` and review all see it. `cli.cmd_commit` also calls `tracking_violations` but is outside this task's files (and `[gates] scope = "block"`), so `ws commit` still commits an epics change; settle then stops the branch.
Rejected: making the argument required, which breaks `cmd_commit` until `cli.py` changes. See Gotchas. **Closed.**

## D019 (2026-12-08, EP-04): An epics change no longer changes the verified code tree

`verify.code_tree` drops `snapshot.tracking_paths` from the tree it hashes, so with the epics folder added there, a commit that changes only specs leaves a recorded verification current. Specs aren't code, so this reads as intended.
Rejected: keeping the epics folder in the code tree, which would need a second list just for verify. **Closed.**

## D020 (2026-12-08, EP-03): `ws epic list` hides by shown status, so an epic derived done needs `--all`

Default `ws epic list` hides done and dropped rows, and now judges that by the shown (derived) status, the same one it prints. C2's epic (one feature done, one dropped) is shown as `done` by `ws epic list --all` and `ws epic show core`, and is hidden by plain `ws epic list`. The C2 test checks `--all`, and also that plain `list` hides it.
Rejected: filtering on stored status, which would list an epic whose features have all settled for ever (its stored status never becomes done), printed as `done` in a list that claims to hide done ones. **Open.** (C2 says "ws epic list shows it as done"; if that means the plain list, the filter has to change.) **Closed.**

## D021 (2026-12-08, EP-03): Show prints the stored status beside the shown one when they differ

`ws epic show` prints `(active; stored planned)`, so a reader sees both without opening `epics.json`. The list lines print only the shown status, to keep their columns.
Rejected: printing only the shown status, which hides why `ws epic status` might refuse a change. **Closed.**

## D022 (2026-12-08, EP-03): A link added after close doesn't change the close record (D014's question)

`closed.features` is written once, by `ws close`. A feature linked to a closed row later (the backfill) shows that row under `workstreams:` but not as "Implemented by", and its stored status stays where it is. So a backfilled feature that a closed workstream really built has no way to become done: only close marks done (D001, D009), and the row is already closed. EP-09's backfill needs an answer for this, such as a coordinator-only `ws close --record` for a closed row. **Open.**

## D023 (2026-12-08, EP-03): `ws close` checks a `--done` feature still exists in the index; `--leave-open` doesn't

Marking done needs the feature's row; leaving open writes nothing to the index, so a link to a feature since deleted can still be settled with `--leave-open` (same reasoning as D011). Named refs must be ones the row links, a ref named both ways is refused, and a row with no feature links closes as before and refuses any `--done`/`--leave-open`.
Rejected: refusing close until stale links are removed with `ws link --remove`. **Closed.**

## D024 (2026-12-08, EP-03): `closed.commit` is printed in full in "Implemented by"

D-CLOSE says "Implemented by <ws> (<closed.commit>)"; the stored value is the full sha, printed as is.
Rejected: shortening it, which would need an abbreviation length nothing else here sets. **Closed.**

## D025 (2026-12-08, user): The edit hook refuses only epics.json; spec .md files under the epics folder can be edited with file tools on any checkout

Closes: D017.

Changes: EP-07.

Spec prose has to be written by someone, and refusing file-tool edits pushed agents to the shell, which the hook can't see. epics.json carries ids and status that only ws epic and ws close write, so it stays refused. The settle and ready gates still stop a task branch that changes anything in the epics folder (D-GUARD, the plan's rule). Rejected: refusing every file in the folder, and allowing spec files only on the integration branch. **Closed.**

## D026 (2026-12-08, user): Add ws close --record: on a done workstream, --done and --leave-open settle features linked after close, mark the done ones done and add them to closed.features

Closes: D022.

Changes: EP-09.

Backfilled features of already-closed workstreams otherwise can never become done, since only ws close marks done (D001, D009) and it runs once. --record writes the close record for a done row after the fact, under the same naming rules as close, and changes nothing else on the row. Rejected: leaving it as a known gap for EP-09's proposal to name. **Closed.**

## D027 (2026-12-08, EP-05): Each epic and feature in the snapshot carries `status` (shown) and `storedStatus`

`status` is `epics.derived`'s shown status, so a UI reading `status` draws what `ws epic list` and `ws epic show` print; `storedStatus` is the index value, which a UI needs to explain a refused `ws epic status` (the same reason as D021). The other copied keys are the index's own row keys (`id`, `title`, `summary`, `created`, `features`), plus `ref` on a feature and `workstreams` (every registry row that links to it, open or closed, in registry order, from `epics.linked`).
Rejected: `status` as stored plus a separate `shownStatus`, which would make the plain key disagree with every CLI view; and copying the stored row whole, which would let a hand-added key break the closed schema rows. **Closed.**

## D028 (2026-12-08, EP-05): An unreadable `epics.json` gives `epics: []`, `revisions.epics` = the sha256 of its bytes, and an `invalid` error finding with no workstream

A broken index shouldn't stop the snapshot (and so every UI) from drawing the registry, the same as a broken queue (`test_a_broken_queue_is_a_finding_and_the_rest_still_draws`). The revision is still the file's hash, so a fix to it is seen as a change.
Rejected: letting `epics.load`'s `WsError` fail `ws snapshot`, and a new finding kind, which would grow the schema's health `kind` enum for a case `invalid` already covers. **Closed.**

## D029 (2026-12-08, EP-05): `epics` and `revisions.epics` are required in the schema

The code always writes both, matching how the schema treats `refresh` and the task graph facts (the schema requires what the code always writes). `snapshotVersion` stays 1: the UIs ignore keys they don't read, and `revisions` is read by key in both (`ui/vscode/src/cli.ts` `runAct`, JetBrains `Snapshots.revisions`).
Rejected: leaving them optional, which would let a snapshot without them validate. **Closed.**

## D030 (2026-12-08, EP-06): The rules block is capped at 1500 characters of rule lines, each heading cut at 160

`brief.MAX_RULES_CHARS = 1_500` across all linked specs and `MAX_RULE_CHARS = 160` per heading; rules past the cap become `- (N more in <spec path>)` under their spec. D-BRIEF puts the block before the decisions log so decisions trim first, but the rules block itself has to be bounded or 200 long rules would push the brief past `DEFAULT_MAX_CHARS` on their own (C2). 1500 characters is about 375 tokens of the 4500-token budget (D013). Rejected: trimming the rules by the brief's remaining room, which would make the rules a worker sees depend on how long its task text is. **Closed.**

## D031 (2026-12-08, EP-06): The block is "## Rules you work under", placed after "Builds on" and before "From the plan"

Each spec with at least one `RULEn` heading gets a line `` `epics/core/login.md` (core/login): `` followed by one `- RULEn: title` line per heading; linked specs without rule headings are left out, and a workstream with no links gets no block. Epic specs are listed when the epic is linked, each followed by its linked features' specs. Rejected: putting it before Acceptance, which would put spec text ahead of what the task asks. **Closed.**

## D032 (2026-12-08, EP-06): Spec refs are read from the whole plan body outside code fences, and `epic#Rn` refs are checked too

T8 says the refs live in requirement text; a ref in a trap or design section is just as much a citation, so `plan.spec_refs` scans every line outside fences. A ref has to start a word (not after `/`, `.`, `#`, `-` or a word character), so `docs/core/login#R9` and URLs aren't read as refs. The item id may be `Rn`, `ACn` or `RULEn` (the spec ids `epics.SPEC_ID_RE` knows). An epic-level ref like `core#R1` is checked against the epic spec and the workstream's `epics` links. A ref to an epic or feature missing from the index warns that it doesn't resolve and skips the link check. Rejected: limiting the scan to `### Rn` sections, which would miss refs in traps and designs. **Closed.**

## D033 (2026-12-08, EP-06): `ws validate` adds the spec ref warnings in `cli.cmd_validate`

`cli._spec_ref_warnings` reads each registered workstream's PLAN.md and adds `plan.spec_ref_warnings` to the report, both for `ws validate` and for `ws validate -w <id>`. `ws seed --from-plan` prints them through the warnings `plan.seed_from_plan` returns. Rejected: one line in `registry._queue_problems` beside `plan.citation_warning`. It would fit better there, but `registry.py` isn't in the task's file list, and the evidence check's file gate refused it. **Closed.**

## D034 (2026-12-08, EP-08): The plan-epic prompt is the plain plan prompt, and never mentions epics

The scenario should show the config, `ws new`'s refusal and the ws-plan skill bring the link in, as plan-cases does for cases; a prompt naming the epic would prove only that the agent can follow it. The test pins it (`scenario.prompt == PLAN_PROMPT`). Rejected: a prompt that names the epic. **Closed.**

## D035 (2026-12-08, EP-08): The sample workstream `demo` is linked to the one epic, `basics`

Under required, `ws new demo` in `build_repo` is refused without a link, and an unlinked `demo` would make `ws validate` fail before the agent starts. With one epic, `demo` links to it too, so the planner sees an epic that already has a workstream. Rejected: a second epic for `demo` (the task says one epic), and leaving `demo` unlinked. **Closed.**

## D036 (2026-12-08, EP-08): The unlinked stub gets its row past the refusal by turning the rule off for its own `ws new` and restoring the config

`ws new` refuses an unlinked row under required, and `ws link --remove` won't take the last epic (D012), so a stub that merely omits `--epic` is never registered and the check would say "`notes` isn't registered", not name the link. Switching `required` off for one command and putting the config back byte for byte leaves exactly an unlinked registered row, with no other change for the check to report. The check then reports both the missing link and the `ws validate -w notes` failure it causes. Rejected: hand-editing the registry to drop the link after a linked `ws new` (the same end state, but it reads as tampering with the registry rather than planning without a link). **Closed.**

## D037 (2026-12-08, EP-08): The check reads the row's `epics`, not `features`

A feature link records its epic in `epics` (D013), so a planner that links `basics/<feature>` also passes. The sample epic has no features. Rejected: requiring an explicit `--epic`. **Closed.**

## D038 (2026-12-08, EP-11): --record with nothing left to settle is refused

A done row whose every linked feature is already in `closed.features`, run with `--record` and no `--done`/`--leave-open`, exits non-zero with "nothing to record" rather than succeeding as a no-op, so a mistyped workstream id or a forgotten `ws link` shows up. Rejected: exiting 0 and writing nothing. **Closed.**

## D039 (2026-12-08, EP-11): --record refuses --prune, --purge and --allow-deferred, and a done row with no `closed` object

D026 says --record changes nothing on the row but the close record, so the folder flags are refused rather than ignored, and --allow-deferred (a queue check --record doesn't make) is refused too. A done row without `closed` would need an invented `closed.commit` to stay schema-valid, so it is refused; every done row in this repo's registry has one. Rejected: ignoring the flags silently, and creating a `closed` object for such a row. **Closed.**

## D040 (2026-12-08, EP-11): --record skips the texts-to-apply warnings and the release notes plain close prints

Those belong to the close itself, which already happened. Rejected: printing them again on every --record. **Closed.**

## D041 (2026-12-08, EP-07): The protocol's epics.json row names "the CLI's `epic` commands" rather than `ws epic`

`tests.test_protocol.test_every_command_they_mention_parses` parses every backticked `ws ...` in the protocol and skills, and `ws epic`, `ws epic new` and `ws epic status <ref> <status>` alone don't parse. The row keeps "only `ws close` marks a feature done". Rejected: a full `ws epic new <ref> --title ... --summary ...` in a table cell, which is long for the files table. **Closed.**

## D042 (2026-12-08, EP-07): Acceptance 3's Copilot half is not met; the Copilot adapter stays uninstalled

There is no `copilot` adapter (it is `copilot-cli`), and this repo's `.workstream/adapters.json` lists only `claude-code`, so `.github` holds only `workflows`. Installing `copilot-cli` would add six files and an `adapters.json` entry, a project setup change the plan didn't name, with Copilot evals out of scope. Rejected: installing it here to make the check pass. **Open.**

## D043 (2026-12-08, user): Install the copilot-cli adapter in this repo so ws adapt copilot-cli --check exits 0

Closes: D042.

Changes: EP-09.

EP-07's acceptance asked for the Copilot copies to check clean, and this repo never installed that adapter. Installing it keeps both agents' copies of the skills current with the epics rules. Rejected: dropping the Copilot half of the item. **Closed.**

## D044 (2026-12-08, EP-09): The backfill uses three epics and ten features, with fix batches linked to the epic only

Features follow what each workstream built for a user (setup, planning, landing, specs, adapters, measurement, and one per view). The five fix-batch workstreams (run_feedback, left_open, loose_ends, mbz_feedback, tidy_up) fixed many small things, so they link to `core` alone and record no feature. Rejected: a feature per workstream, which would make 21 features of one workstream each. **Closed.**

## D045 (2026-12-08, EP-09): Backfilled feature specs are filled before they are marked done, with lasting scope rules as RULEn

`ws close --record --done` marks a feature done, and `ws validate` fails a done spec that keeps a placeholder (D002), so `backfill_specs.py` fills each feature spec first. Its rules are the lasting parts of the builders' scope rules; rules about the workstream itself ("fix only your task's issue") are left out. Epic specs stay scaffolded while their stored status is proposed. Rejected: leaving the specs as templates, which fails `ws validate`. **Closed.**
