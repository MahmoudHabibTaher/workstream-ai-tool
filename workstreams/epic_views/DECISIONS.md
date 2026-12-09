# Decisions: Epics in the views

Settled judgment calls, closed unless new evidence shows up. Append, never rewrite. To reverse an entry, add one that supersedes it.

Entry shape: `## Dnnn (YYYY-MM-DD, <who>): <the call>`, then the reason and the rejected alternative, ending **Closed.** or **Open.**

---

## D001 (2026-12-09, user): scope approved

Surfaces: all four, the Claude Code pane, the web UI (ws serve), VS Code and JetBrains (user, 2026-12-08).
Writes: create an epic or feature, set a stored status (proposed, planned, dropped; done only where ws act allows it), and link or unlink a workstream, each a new guarded ws act action. Marking a feature done stays with ws close. Read-only views and "status and link only" were ruled out (user).
Proof: the owner checks all four surfaces by hand at the end, as jetbrains_ux, vscode_ux and pane_ux did; automated-only and IDE-only checks were ruled out (user).
Linked to the views epic and a new feature, views/epics.

Approved by user on 2026-12-09. **Closed.**

## D002 (2026-12-09, EV-01): unlinkable is computed by a factored-out `registry.unlink_refusal(project, ws, epic_refs)`

`link(..., remove=True)` now raises with it, and the snapshot calls it per linked row with `[epic]` for an epic and `[]` for a feature, so a feature unlink is always offered (removing a feature never takes an epic). Rejected: restating "only epic under required" in snapshot.py. **Closed.**

## D003 (2026-12-09, EV-01): `epics.status_choices(data, rows, ref)` wraps `status_refusal`

It lists STATUS_VALUES in order, minus the current status and any refused one, so `statusChoices` order is proposed, planned, done, dropped. `set_status` now loads the registry only when the status asked is `done`, as before. Rejected: building the list inline in snapshot.py. **Closed.**

## D004 (2026-12-09, EV-01): `implementedBy[].commit` is string or null

`registry.close` writes the commit, but `cli.py` already treats a missing one as "no commit", so the schema allows null rather than failing on an old record. Rejected: string only. **Closed.**

## D005 (2026-12-09, EV-02): Epic writes refuse on a dirty registry too, not only link and unlink

R5 says every write is refused "with a dirty registry or epics path"; T3 names the registry only for link and unlink. `check_epic_checkout` refuses all four epic actions on a dirty registry or any dirty path under `epics.folder(project)`, matching R5 and the workstream actions (which all refuse on a dirty registry). Rejected: letting epic-new and epic-status run over a dirty registry, which an orchestrator may be mid-way through writing. **Closed.**

## D006 (2026-12-09, EV-02): `--expect-registry` is optional for epic-new and epic-status, checked when given

D-ACT gives those two only `--expect-epics`, but `epic-status done` on an epic reads the registry (an open linked workstream refuses it). A surface may pass `--expect-registry` and it is compared; link and unlink require it. The argparse `required=True` moved into `act.act` ("<action> needs --expect-registry"), so the workstream actions still require it. Rejected: requiring it for all epic actions (contradicts D-ACT's syntax); ignoring it when given. **Closed.**

## D007 (2026-12-09, EV-02): Flags are scoped per action, refused when misplaced

`-w` is refused on epic-new and epic-status; `--title`/`--summary` outside epic-new, `--status` outside epic-status; `--task`/`--notes`/`--expect-tasks` on an epic action, and `--ref`/`--title`/`--summary`/`--status`/`--expect-epics` on a workstream action, are refused, the way `check_arguments` already refuses `--task` outside unclaim. Rejected: silently ignoring them. **Closed.**

## D008 (2026-12-09, EV-02): The placeholder warning moved to `act.placeholder_warning`, and `ws epic status` calls it

`ws act epic-status` prints it as a second line after the commit line (or after `no change`), with the same text `cmd_epic` printed; `cmd_epic` now calls the same function, so the two can't drift. Rejected: copying the block. **Closed.**

## D009 (2026-12-09, EV-03): /api/spec gives 400 for a ref that doesn't parse, 404 for a well-formed ref with no row

C4 says only "an error status". A malformed ref (`../x`) is a bad request, like `/api/doc`'s
400 for an unknown name; a well-formed ref that names no epic or feature is not found, like the
other read routes' 404 on an unknown id. A listed ref whose spec file is missing reads as
`"text": null`, as `/api/doc` does. Rejected: one status for both, which hides which mistake a
client made. **Closed.**

## D010 (2026-12-09, EV-03): An epic body's `expectEpics` may be "", the other epic fields are passed through for act_epic to judge

`expectEpics` must be a string but may be empty ("" means no epics index yet, as the CLI's
`--expect-epics ""`). `title`, `summary`, `status`, `workstream` and `expectRegistry` only have
to be text or absent; which apply to which action is left to `act.check_epic_arguments`
(D007), so a misplaced one comes back as a 409 with ws act's text. Rejected: re-checking the
per-action flags in serve.py, which would let the two drift. **Closed.**

## D011 (2026-12-09, EV-04): A spec read's 404 is an answer, so an unknown ref draws the snapshot's not-found line

The epics screen reads `/api/spec` through a new `api.getJsonOrNull`, and `refresh` accepts a screen's fetch as either a URL or a function. On a 404 the spec is null and the page draws `epicLookup`'s "No epic or feature called <ref> in the epics index." from the snapshot, instead of the whole page turning into the error box. Rejected: fetching the spec as a plain URL, where D009's 404 would replace the page with the server's error and the not-found line would never show. **Closed.**

## D012 (2026-12-09, EV-04): Epic writes go through the existing confirm overlay, with inputs in it

`askEpic` opens `epicConfirm`'s box (revisions copied when it opens, as `ask` pins them). A new epic or feature takes an id, title and summary as inputs; status, link and unlink take a select holding exactly the row's choices. Typing only rewrites the commit line's text in place, so the box's redraw fingerprint (and a live update) never rebuilds it under the cursor. The moved-warning compares the registry and epics hashes for an epic box. New epic (tree) and New feature (an epic's page) are always shown: the snapshot carries no offer for epic-new, and ws act decides. Rejected: a separate form screen, which D-VIEWS doesn't call for. **Closed.**

## D013 (2026-12-09, user): Widen EV-06, EV-08 and EV-09 files to the test and model files their work needs

EV-06's Open Spec integration check lives in ui/vscode/test/integration/; EV-08's new tab breaks HealthViewTest's exact tab list, and its cases need unittest wrappers in tests/test_jetbrains_files.py; EV-09's stale-write refusal needs revisions.epics in logic/Model.kt and Snapshots.kt. The plan missed these. Rejected: hand-editing the queue past the edit hook. **Closed.**

## D014 (2026-12-09, EV-06): Open Spec is a context-menu entry in the Open group, not inline and not on click

`menus.test.ts` holds every item and title menu entry to the Run, Workstream, Task or Open group, so an inline button (group `inline`) would need that pinned check loosened. Its `when` matches `viewItem =~ /^(epic|feature)( |$)/`, so the later `epicact:<write>` words can be added to the contextValue without changing it. Rejected: an inline button (loosens menus.test.ts); opening the spec on click (a click on an expandable row is expected to expand it). **Closed.**

## D015 (2026-12-09, EV-06): each case runs as its own node test through a Python wrapper

The case command is `make test TESTS={test}`, which runs unittest ids only, so `EpicsLogicCaseTests` runs `node --test --test-name-pattern=^C<n>: test/logic/epics.test.ts` and requires exactly one test to pass (`ℹ pass 1`), so a name that matched nothing fails. Like the existing `LogicTests`, the class skips where node isn't installed. Rejected: linking all three cases to `LogicTests.test_the_logic_modules`, which runs every logic test at once. **Closed.**

## D016 (2026-12-09, EV-06): the integration check is a new `epics` case in runTest.ts

`runTest.ts` builds a project with `ws epic new views`, `ws epic new views/epics` and `ws link -w alpha --feature views/epics`, and `suite.ts` checks the tree and runs Open Spec on both rows. The `project` case also checks the empty-state message. These two files weren't in the task's expected file list. Rejected: adding epics to the `project` case's sample, which would change what its existing checks see. **Closed.**

## D017 (2026-12-09, EV-06): an epic's own linked workstreams are listed after its features

An epic's children are its features, then the workstreams linked to the epic. Since linking a feature also links its epic, a workstream linked to a feature shows twice: under the feature and under the epic. Rejected: hiding an epic's links that a feature already shows, which would mean working out link facts the snapshot doesn't give. **Closed.**

## D018 (2026-12-09, EV-06): a null shown status falls back to the stored status, then `unknown`

The schema allows `status` (shown) to be null. In that case the row shows the snapshot's `storedStatus`, and `unknown` if that is null too. Both are snapshot facts, so nothing is derived. Rejected: showing a blank label, which would hide the only status the snapshot gives. If the scope rule should forbid even this fallback, show `unknown` only. **Open.**

## D019 (2026-12-09, EV-08): The Epics tab sits second in the tool window, after Workstreams, and HealthViewTest's tab list says so

The tool window's tabs are now `Workstreams, Epics, Review, Health, Budget`, so epics sit next to the workstreams they link. `HealthViewTest.testBudgetRunsAuditOnFirstSelectionAndOnRefreshButNotOnAFileChangeReload` asserts the exact tab list, so I updated that one line in a file outside the brief's list. Rejected: putting Epics last, which would still change that assertion. **Closed.**

## D020 (2026-12-09, EV-08): The detail is plain lines in a read-only JBTextArea, with Open Spec on the tab's toolbar and on double-click

Each line comes from `logic.epicDetail`: ref and title, `Status: <shown> · stored <stored>`, summary, `Spec: <path>`, linked workstreams, an epic's features and a feature's `Implemented by <ws> (<commit or "no commit">)`, which is the wording `ws epic show` uses. A tree row shows the stored status only when it differs from the shown one. The spec path is resolved against the snapshot's `repoRoot`. The tab has no writes and no `revisions.epics` yet: those are EV-09's. Rejected: a TaskPane-style link pane, which would mean refactoring WorkstreamsView.kt, whose appends `test_jetbrains_files.py` pins. **Closed.**

## D021 (2026-12-09, EV-08): each case links to a unittest that runs its Kotlin test through Gradle

The case command is `make test TESTS={test}`, so it runs unittest ids only. `tests.test_jetbrains_files.EpicsCaseTests` runs `./gradlew test` once in `setUpClass`, filtered by `--tests` to the four named Kotlin tests, after deleting the two reports. Each case then requires its own testcase in the Gradle XML report with no failure, error or skipped child, so a filter that matched nothing, a skip or a failure all fail the case. The class skips without a JDK or the local IDE that build.gradle.kts uses, as `make test-jetbrains` is local-only. EV-06 (P2 there) did the same for node. The cost: on a machine that has both, a plain `make test` now runs that one Gradle invocation. tests/test_jetbrains_files.py wasn't in the task's expected file list. Rejected: one Gradle run per case, which costs four runs in `make test`; linking Kotlin ids directly, which the case command can't run. **Closed.**

## D022 (2026-12-09, user): A null shown status falls back to the stored status, then unknown (D018 as proposed)

Closes: D018.

Both are snapshot facts, so the view derives nothing; a blank label would hide the only status the snapshot gives. Rejected: unknown only. **Closed.**

## D023 (2026-12-09, user): Widen EV-09 files to EpicsView.kt and Workstreams.kt

The Epic group goes on the Epics tab's toolbar and popup, with the tab's selection and revisions, so EpicsView.kt must change; Workstreams.kt gains actEpic beside act. The plan missed both, as D013 found for Model.kt and Snapshots.kt. Rejected: moving actEpic into WsActions.kt, another worker round for no gain. **Closed.**

## D024 (2026-12-09, user): Widen EV-07 files to ui/vscode/src/views/epics.ts; C2 passes ref, title and summary as --flag=value arguments

A row's epic write commands show only if its contextValue names them, and only getTreeItem in views/epics.ts sets that; the plan missed it, as D013 found for EV-06. ws act rejects a split value starting with a dash, so each value is joined to its flag, still one argument each. Rejected: moving contextValue elsewhere (no other place sets it); keeping C2's 'separate arguments' wording, which contradicts the code. **Closed.**

## D025 (2026-12-09, EV-09): The Epic group sits on the Epics tab's toolbar and tree popup and under Tools > Workstreams, not on the Workstreams tab

The tab provides `EPIC_ITEM` (the selected epic or feature) and `EPIC_DRAWN` (the revisions it
drew from), and every epic action is off without `EPIC_DRAWN`, so no epic write is offered from a
workstream's screens (out of scope). `Workstreams.Menu` now holds the five groups and
`Workstreams.Registry.Popup` still the four; WsActionsTest and test_the_plugin_xml assert both.
This needed `EpicsView.kt` (toolbar, `PopupHandler`, `uiDataSnapshot`, `drawn`) and
`Workstreams.kt` (`actEpic`, beside `act`), neither in the expected file list. Rejected: finding
the panel from the context component in WsActions.kt to avoid touching EpicsView.kt, which still
leaves the group off the tab's own toolbar; running act from WsActions.kt on a pooled thread to
avoid touching Workstreams.kt, which would duplicate `act`'s notify-then-reload. The plan
missed these two files as D013 found for Model.kt and Snapshots.kt: widening EV-09's files to
them unblocks the task with no code change. If only EpicsView.kt is allowed, the `actEpic` call
can move into WsActions.kt (a pooled thread, then `Workstreams.refresh()`). Settled by D023, which widened the files as proposed. **Closed.**

## D026 (2026-12-09, EV-09): The write pins the revisions the tab was drawn with, taken when the flow opens

`EpicsPanel.drawn` is `Snapshots.revisions` of the snapshot its tree was last drawn from (now with
`epics`); the action reads it from the data context when it starts and passes it to
`runActEpic`, as `ActAction` pins its node's. The confirm says the write will be refused when the
service's latest snapshot has a different registry or epics revision (`epicMoved`). Every epic
write sends `--expect-registry` as well as `--expect-epics` (D006 allows it for epic-new and
epic-status), so R5's "registry changed" refusal holds for all four. A snapshot with no
`revisions.epics` sends no `--expect-epics`, and act refuses for the lack of it. Rejected: pinning
the service's snapshot at confirm time, which could be newer than the tree the person read. **Closed.**

## D027 (2026-12-09, EV-09): Title and summary go as `--title=` and `--summary=`

One argv element each, as `launchArgv` sends `--prompt=`, so a text starting with `-` is still
the value (argparse would read `--title -x` as a missing value). C2's summary starts with `-` and
holds `<b>`, and the test checks it reaches the index as typed. Rejected: `"--title", title`. **Closed.**

## D028 (2026-12-09, EV-09): New Feature is offered on any epic, New Epic wherever the tab drew a snapshot

The snapshot carries no offer for a new ref (as D012 found for the web), so these two aren't
gated further and `ws act` decides. Set Status, Link and Unlink are on only when the row's
`statusChoices`, `linkable` or `unlinkable` is non-empty, and the list popup holds exactly that
list. Rejected: offering New Feature on a feature (for its epic), which the tree's shape doesn't
call for. **Closed.**

## D029 (2026-12-09, EV-09): EV-09's case wrappers share EV-08's single Gradle run

`_GradleCases` holds `run_case`; `EpicsCaseTests` (EV-08) and `EpicWriteCaseTests` (EV-09) each
name their cases, and a module-level `_gradle_cases()` runs Gradle once, filtered to all eight
Kotlin tests, after deleting their reports. So `make test` still makes one Gradle invocation where
a JDK and the local IDE exist. Rejected: a second class-level Gradle run. **Closed.**

## D030 (2026-12-09, EV-09): The plugin version goes to 0.3.0

The Epics tab (EV-08) and its writes are new features, so the minor version moves. Rejected:
0.2.2, a patch bump for new features. **Closed.**

## D031 (2026-12-09, EV-07): Choices and the pinned revisions come from the store's snapshot when the command opens

The Epics view's nodes carry no revisions or offer lists. A write therefore takes both from the snapshot the store holds when its first box opens, from the same snapshot, so what is offered and what is pinned agree. A row that no longer offers the write says "isn't offered here". The confirm warns when the registry or epics hash has moved since then (`epicMoved`). The item's `epicact:` words come from the snapshot the tree was drawn from. Rejected: adding revisions and offers to `EpicNode` in logic/epics.ts, which is EV-06's file and would also be outside this task's files.

`ui/vscode/src/views/epics.ts` sets the `epicact:<write>` words in the item contextValue; D024 added it to the task's files. **Closed.**

## D032 (2026-12-09, EV-07): New Epic is on the Epics view's title (with a project open) and on a root item; New Feature on an epic item

The snapshot carries no offer for epic-new (D012), so these key on the item kind and `workstreams.hasProject`. With several project roots, the title's New Epic first asks which root with a quick pick of the roots the CLI resolved. All five commands are in a new `5_epic` menu group, which menus.test.ts now names alongside the four existing groups. Rejected: putting them in `4_open`. **Closed.**

## D033 (2026-12-09, EV-07): The integration cases C2 to C4 run through a unittest wrapper that builds and runs the whole VS Code suite once

Case commands run unittest ids (D015), so `EpicWritesIntegrationCaseTests` runs `npm run build` and `runTest.js` once, then requires a `case C<n> ok` line, which suite.ts prints only after that case's asserts pass. It skips where node or VS Code isn't installed. This adds about 40s to `make test` on a machine with VS Code. Rejected: changing runTest.ts to run only the `epics` case, which isn't in this task's files. **Closed.**

## D034 (2026-12-09, EV-05): The asks offer `Cancel` and `Not now`, and the text comes from "Other"

`$.ui.ask` takes 2 to 4 option labels and pads fewer with Yes and No. So the id, title and summary asks offer `Cancel` and `Not now`. Picking either one, an empty answer, or dismissing the ask ends the flow and sends nothing. Rejected: padding the asks with Yes and No, which reads as a confirmation rather than a request for text. **Closed.**

## D035 (2026-12-09, EV-05): A choice flow pins the revisions when its choice screen opens

The list on a choice screen (statuses, or workstreams to link or unlink) comes from the snapshot on screen at that moment. So the revisions are pinned then, and the confirm carries them. A new epic or feature pins its revisions at the first ask, as C3 requires. Rejected: pinning when the confirm opens, which could be newer than the list the person chose from. **Closed.**

## D036 (2026-12-09, EV-05): Every epic write sends `--expect-registry` and `--expect-epics`, each joined to its flag

This matches D006, D024 and D026 on the other surfaces. `epicArgv` passes every value as `--flag=value`, so a title starting with `-` stays one value. Rejected: passing `--flag value` as two arguments, which `ws act` refuses for a value that starts with a dash. **Closed.**

## D037 (2026-12-09, EV-05): New epic is always shown on the tree, and New feature on every epic's page

The snapshot carries no offer for `epic-new`, and `ws act` decides, as D012 settled for the web UI. Set status, Link and Unlink are shown only when the row's own list is non-empty. Rejected: having the pane judge whether an id is free, which the scope rule forbids. **Closed.**

## D038 (2026-12-09, EV-05): The cases run as one `claude plugin test` run, read by unittest wrappers

`claude plugin test` has no name filter. So `tests.test_mod_files.EpicsCaseTests` runs it once and checks each case's own lines. It is skipped where the `claude` CLI is missing. On a machine that has the CLI, a plain `make test` now runs the pane's suite once, in about 1 second. Rejected: linking cases to `make test-mod`, which the case command can't run by name. **Closed.**
