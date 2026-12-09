# Epics in the views

## Context

`epics` (closed 2026-12-08, record `docs/decisions/0024-epics.md`) gave the project Epic -> Feature specs, links on registry rows, and an `epics` list in `ws snapshot`. Its D001 kept the UIs out of scope, so the Claude Code pane, the web UI (`ws serve`), the VS Code extension and the JetBrains plugin all read the snapshot and ignore `epics`. This workstream draws epics and features in all four. Each surface can also create them, set their status, and link or unlink a workstream.

The outcome: on every surface a person sees the epic/feature tree with each item's shown status, the workstreams linked to it, and which closed workstream implemented a feature. They open a spec, and make three kinds of write, each through `ws act` with a stale view refused. The owner checks all four surfaces by hand at the end.

Out of scope:
- marking a feature done (only `ws close` does that, D009 of `epics`);
- editing spec text in a UI (the spec opens for reading or in the editor);
- closing or creating a workstream from a UI;
- linking from a workstream's own screens (links are made from the epic or feature);
- bringing the pane's existing pause/resume/unclaim/sync confirm in line with pinned revisions (T9);
- the open items 0024 left in the CLI;
- Copilot evals.

Binding rules from 0016 and 0019:
- every write goes through `ws act`;
- a UI decides nothing, so every fact and every choice it offers comes from the CLI;
- hashes are pinned when the confirm opens;
- repo text is shown as text;
- no project names appear in UI sources;
- the other workstream plugin contributes ideas only.

The workstream links to the `views` epic and a new feature, `views/epics` ("Epics in the views"), created with `ws epic new` before `ws new`.

## Requirements

### R1: Every surface shows the epic tree
The pane, web UI, VS Code and JetBrains each list every epic with its features, each one's shown status, the workstreams linked to it and, for a feature, "Implemented by <ws> (<commit>)". Each one also opens an epic's or feature's spec.

### R2: Every surface creates an epic or a feature
Given an id, title and summary, the spec and index row are written as `ws epic new` writes them, as proposed.

### R3: Every surface sets a stored status, offering only what would be accepted
The choices come from the CLI. A feature is never offered done, a done feature is offered nothing, and an epic with features is never offered done.

### R4: Every surface links and unlinks a workstream to an epic or feature
It offers only workstreams that can be linked or unlinked. Under `[epics] required`, a workstream's last epic is never offered for unlinking.

### R5: Every write is one guarded, committed `ws act`
Each write is one commit on the integration branch. It is refused, with nothing written, in these cases:
- on another branch;
- with a dirty registry or epics path;
- when the registry or the epics index changed since the view was drawn.

### R6: The facts are in the snapshot without breaking UIs
New keys are added to epic and feature rows, `snapshotVersion` stays 1, and `schema/snapshot.schema.json` matches.

### R7: Proven by hand in all four surfaces
On a sample, the owner sees the tree, creates an epic and a feature, sets a status, links and unlinks a workstream, and sees a stale write refused in the pane, the web UI, VS Code and JetBrains. The results go in `docs/decisions/0025-epic-views.md`.

## Traps

### T1: `ws act` is built around a workstream, and epic writes have none
`cmd_act` refuses without `-w` (`src/workstream/cli.py:1227-1231`). `act.act` takes `ws_id` as required and looks the row up (`src/workstream/act.py:158-175`). `ws serve` requires `workstream` in the body (`src/workstream/serve.py:406`). Creating an epic or setting its status names a ref, not a workstream. Add a sibling entry point, `act.act_epic`, which shares `check_checkout`, `commit` and `restore`. Don't stretch `act.act`'s signature further.

### T2: Two tests pin the action list exactly
`tests/test_act.py:262` asserts `set(act.ACTIONS) == set(snapshot.ACTION_STATUSES)`, and `:444` asserts `ACTIONS == ("pause","resume","unclaim","sync")`. Those are the workstream-row actions. Keep `ACTIONS` as it is, and add `EPIC_ACTIONS = ("epic-new","epic-status","link","unlink")`. The argparse `choices` at `cli.py:1612` take both. Add a test pinning `EPIC_ACTIONS` in the same style.

### T3: The dirty check can't see the epics folder
`check_checkout` (`act.py:57-74`) keeps a dirty path only when `snapshot.tracking_owner` (`snapshot.py:147-156`) returns `""` or the workstream's id. That function returns `None` for anything under `epics/`, so a half-written `epics.json` would pass. An epic write must refuse on any dirty path under `epics.folder(project)`. `link` and `unlink` must also refuse on a dirty registry.

### T4: There is no epics hash to compare, and "no index" is the empty string
`check_revisions` (`act.py:77-82`) compares only the registry and the queue. The snapshot's `revisions.epics` is `""` when `epics.json` doesn't exist (`snapshot.py:487-488`). `--expect-epics ""` must therefore match a missing index, which is the first `epic-new` in a fresh project. Any other value must match the file's sha256.

### T5: A new spec file is untracked, and `git commit --only` won't take it
`act.commit` runs `git commit --only -- <paths>` (`act.py:147-155`). For a path git has never seen, that fails with "pathspec … did not match any file(s) known to git". Prove it on a scratch repo before relying on it. `epic-new` must `git add` the new spec before committing. On a refusal, `restore` (`act.py:135-141`) must unlink the spec, undo the add, and remove an `<epic>/` folder that the write created and left empty. The originals map has to include the spec path (as `None`) and `epics.json` before the write.

### T6: The status rules live inside the function that writes
`epics.set_status` (`src/workstream/epics.py:174-198`) checks and writes in one call. Without a check the snapshot can call, the snapshot can offer status choices only by duplicating its rules. Factor out `epics.status_refusal(data, rows, ref, status) -> str | None`. `set_status` raises with it, and the snapshot offers each status for which it returns `None` (other than the current status).

### T7: The snapshot schema is closed per row
`schema/snapshot.schema.json` sets `additionalProperties: false` on the `epic` and `feature` defs, so every new key needs a schema entry. Each new key goes in as required, because the CLI always emits it, as 0024's D027 to D029 did. The UIs check only `snapshotVersion === 1`:
- `ui/mod/hooks/data.ts:84-104`;
- `ui/vscode/src/cli.ts:88-95`;
- `Cli.kt:83-97`.

The version stays 1.

### T8: The web UI opens documents by name, never by path
`read_doc` takes names only from `snapshot.NARRATIVE_FILES` (`serve.py:200-207`, `snapshot.py:26-31`). A spec gets its own route, `GET /api/spec?ref=<ref>`. It parses the ref with `epics.parse_ref`, checks it with `epics.find`, and reads `epics.spec_path`, so a client never names a path. The new `/api/act` body fields go through the same cookie and write checks (`serve.py:399-404`).

### T9: The pane has no text field, and its confirm doesn't pin revisions
- **No text field.** The pane draws no input. `$.ui.ask(question, options)` opens the engine's AskUserQuestion dialog and resolves to the text typed under "Other". It takes only 2 to 4 options, and it rejects when dismissed or in a `-p` run (types in the plugin-authoring skill, `ui.ask`). Use it for the id, title and summary. A dismissal sends nothing.
- **Choices are Buttons.** A list of choices, such as workstreams to link or statuses, is drawn as a screen of Buttons from the snapshot, because `ask` can't hold more than four.
- **The existing confirm isn't pinned.** `confirmAct` passes the latest `snap.revisions` (`ui/mod/hooks/register.tsx:91-102`), not the revisions held when the confirm opened. New epic writes must pin them at confirm open. Fixing the existing four writes is out of scope and goes in the record.

### T10: File-scan tests pin exact lists and argv literals
Change these on purpose in the same task, and never loosen a check:
- **Web:** `tests/test_web.py:79-85` (only `api.js` POSTs, with the exact `expectRegistry`/`expectTasks` strings), `:101-103` and `:129-133`.
- **Pane:** `tests/test_mod_files.py:47-51` (the act argv literal).
- **VS Code:** `tests/test_vscode_files.py:121-133` (the command `when` regexes), `:176-191` (container and view ids), `:247-262` (the `cli.ts` argv) and `ui/vscode/test/logic/menus.test.ts:69-116`.
- **JetBrains:** `tests/test_jetbrains_files.py:233-238` (the ordered action ids and the four groups) and `:288-299` (the `Cli.kt` argv), plus `WsActionsTest.kt:287` and `:301`.

### T11: Each UI's write list and targeting assume a workstream
The write lists are `WRITES` (`ui/vscode/src/logic/actions.ts:8`, `logic/Actions.kt:10`) and the pane's `ActAction` union (`ui/mod/types/index.d.ts:46`). Their targeting, `targetOf`/`pinnedOf` (`Actions.kt:37-54`) and `pickedTarget` (`actions.ts:54-56`), resolves a workstream. Epic writes target a ref and carry text, so give them their own path. Don't add them to `WRITES`.

### T12: The commit message names a workstream
`commit_message(ws_id, action, task)` (`act.py:40-41`) gives `<id>: <action>`. A ref such as `core` could also be a workstream id, and `epics` is one. Epic writes commit as `epic <ref>: <action>[ <status|ws>] (ws act)`.

### T13: User text is argv, never a shell string, and repo text is text
Titles and summaries reach `ws` as separate argv elements, which every surface's process call already does. Displaying them follows each surface's sink rules:
- the web UI's markup-sink scan (`test_web.py:54-69`);
- JetBrains' `SINK` through `Text.kt` (`test_jetbrains_files.py:30-33`).

### T14: A known flaky JetBrains test under settle
0024 records the JetBrains review test failing twice under `ws settle`'s post-merge check and passing on every rerun. If it recurs, report it in the evidence and rerun. Don't chase it in a task here.

## Design

### D-FACTS: The snapshot says what each row offers
In `snapshot._epic_row` and `epics_facts` (`snapshot.py:474-504`), every epic and feature row gains these keys:
- `spec`: repo-relative, from `epics.spec_path`.
- `statusChoices`: stored statuses `ws act epic-status` would accept now, other than the current one, from `epics.status_refusal`.
- `linkable`: ids of workstream rows not yet linked to this ref, at any status (D014 of `epics`).
- `unlinkable`: ids of rows linked to it whose unlink `registry.link(..., remove=True)` would accept. Under required, a row whose only epic is this one is left out.

Feature rows also gain `implementedBy: [{workstream, commit}]`, from `epics.implemented_by`. `epics.status_refusal` is factored out of `set_status` (T6). The unlink rule is factored out of `registry.link` the same way, if needed, so the snapshot never restates it. All keys are added to the schema as required (T7). Tests go in `tests/test_snapshot.py`, `tests/test_epics.py` and `tests/test_schema.py`. Rejected: having each UI work the choices out from `storedStatus` and links, which breaks "the UI decides nothing" four times over.

### D-ACT: Four epic actions on `ws act`
- `ws act epic-new --ref E[/f] --title T --summary S --expect-epics <sha|"">`
- `ws act epic-status --ref R --status S --expect-epics <sha|"">`
- `ws act link -w W --ref R --expect-registry <sha> --expect-epics <sha|"">`
- `ws act unlink -w W --ref R --expect-registry <sha> --expect-epics <sha|"">`

`act.act_epic` checks the arguments, then the checkout (integration branch; registry and epics folder clean, T3), then the revisions (T4). It runs `epics.create`, `epics.set_status` or `registry.link`, with `--epic` or `--feature` chosen by the ref's shape. It keeps the original bytes and commits only the changed paths, adding a new spec first (T5), with T12's message. The "no change" path matches `act.act`'s. `epic-status` prints `set_status`'s placeholder warning as a second line, the way `cmd_epic` does (`cli.py:288-295`).

`cmd_act` sends an epic action to `act_epic` and requires `-w` only for `link` and `unlink`. Tests go in `tests/test_act.py`, in the style of its existing refusal and commit tests, and include one that holds snapshot offers equal to `ws act` acceptance (as `test_act_reads_the_one_table_in_snapshot` does). Rejected: a separate `ws epic-act` command, which would give a second guarded writer.

### D-SERVE: The web server passes epic writes and serves specs
`/api/act` sends a body whose `action` is in `act.EPIC_ACTIONS` to `act.act_epic`, under the same `act_lock`. It requires `ref` and `expectEpics`. It takes `title`, `summary`, `status` and `workstream` as text, by action. `GET /api/spec?ref=` serves a spec (T8). Tests go in `tests/test_serve.py`'s `WriteTests` and `ReadTests`.

### D-VIEWS: Where each surface puts epics
- **Web:** an **Epics** link in the top nav (`app.js:178-182`) and a new screen module, `epics.js`, at `#/epics` and `#/epics/<ref>`. The screen shows the tree, and a ref page shows the rendered spec, the linked and implementing workstreams, and buttons for its offered writes. New epic and feature forms are inputs in the confirm overlay. `api.js` gains `actEpic`, which keeps the existing exact strings.
- **Pane:** an **Epics** button on the Registry screen. Screens `epics` (the tree as buttons) and `epic` (one ref: the spec read with `readText` from `spec`, the links, Implemented by, and the actions). Text comes from `$.ui.ask`, and choice lists are Button screens (T9). The `View` shape is bumped.
- **VS Code:** an **Epics** tree view in the `workstreams` container: epic, then feature, then linked workstream. The item `contextValue` keys on the `epicact:<write>` words drawn from the row's offers. The spec opens with `vscode.open`. New epic and feature use `showInputBox` through `Ui`; status and link use quick picks fed only from `statusChoices`, `linkable` and `unlinkable`.
- **JetBrains:** an **Epics** tab in the tool window, with a tree on one side and the selected ref's detail on the other (0019's master-detail). Writes go in a fifth action group, **Epic**. Text comes through `Text.ask`, and choices through a list popup from the snapshot. The spec opens with `OpenFileDescriptor`.

Every surface's confirm names the commit it will make and pins `revisions.registry` and `revisions.epics` when it opens. A refusal is shown as it is, and the view re-snapshots.

### D-PROOF: One hand check across the four surfaces
EV-10 builds a sample from a wheel, as 0019's checks did: `ws` installed into a clean venv, a project with `[epics] required = true`, one epic with one feature, two workstreams, and `main` moved once. The owner checks each surface:
- the tree draws;
- a spec opens;
- a new feature is created;
- a status is set, and the done feature offers none;
- a link and an unlink are made, and the last epic isn't offered;
- a write is refused after a shell commit changes `epics.json` while the confirm is open.

Results and smaller calls go in `docs/decisions/0025-epic-views.md`.

## Tasks

| id | title | blocked by | notes |
|---|---|---|---|
| EV-01 | Epic facts in the snapshot | | |
| EV-02 | Epic writes through ws act | EV-01 | |
| EV-03 | ws serve: epic writes and specs | EV-02 | |
| EV-04 | Web UI: Epics screen and writes | EV-03 | |
| EV-05 | Pane: Epics screens and writes | EV-02 | foreground (make test-mod) |
| EV-06 | VS Code: Epics view | EV-01 | |
| EV-07 | VS Code: epic writes | EV-02, EV-06 | shares package.json and test_vscode_files.py with EV-06 |
| EV-08 | JetBrains: Epics tab | EV-01 | |
| EV-09 | JetBrains: epic writes | EV-02, EV-08 | shares the view and tests with EV-08 |
| EV-10 | Prove it by hand in all four, and the record | EV-04, EV-05, EV-07, EV-09 | foreground, requires user |

Scope rule: every write is a `ws act` action, and every fact or choice a surface shows comes from the snapshot or a CLI command. No surface works out a status or decides what is allowed.

## End-to-end verification

EV-10 runs `make test`, `make test-mod`, `make test-vscode` and `make test-jetbrains` on the merged tree. On the D-PROOF sample, the owner runs:
- `/reload-plugins` and `/workstreams` in the Claude Code desktop app;
- `ws serve`;
- VS Code with a `.vsix` built from the branch;
- IntelliJ IDEA from `make jetbrains-repo`.

They make each check in D-PROOF. After each write, `git log -1` shows the `epic …: … (ws act)` commit, and `ws validate` stays clean. The stale write leaves HEAD where the shell commit put it. 0025 holds a table of what was seen per surface.
