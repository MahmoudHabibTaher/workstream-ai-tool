# Epic views follow-ups

## Context

`epic_views` (closed 2026-12-09, record `docs/decisions/0025-epic-views.md`) put epics on every surface and left points open. This workstream fixes the ones the owner chose: the pane's unpinned confirms for its four older writes, live redraw on an epics-only change, the id question that gives no rule, a warning lost on success, and five small fixes.

The outcome:
- A stale pane write is refused for every action.
- An edit to the epics index redraws every surface.
- A bad id is caught before the title is asked.
- `ws act`'s warnings reach the person.
- The small defects are gone, and the JetBrains review test stops flaking.

Out of scope:
- the D-PROOF sample's unfilled spec placeholders (a fact of that sample, not a defect);
- `ws update --files` having landed on `main` outside a task (a note, nothing to do);
- checks before the act other than the id (title, summary);
- the gaps in `docs/spec-driven-gaps.md`;
- Copilot evals.

Binding rules from 0016, 0019 and 0025 still hold:
- every write goes through `ws act`, which stays the judge;
- a UI decides nothing of its own, so every fact and rule it uses comes from the snapshot or the CLI;
- hashes are pinned when the confirm opens;
- no project names appear in UI sources.

The workstream links to the `views/epics` feature, since every item is a follow-up of that work.

## Requirements

### R1: Every pane write pins the revisions held when its confirm opened
Pause, resume, unclaim and sync send `--expect-registry` and that workstream's `--expect-tasks` as they were when the confirm opened. If either changes while the confirm is open, the confirm says so, and Confirm is refused with HEAD unmoved.

### R2: An epics-only change redraws every surface
Editing `epics/epics.json` or a spec, with nothing else changing, redraws the pane, VS Code, IntelliJ and the web UI within their usual refresh time, with no manual refresh.

### R3: The id question states the rule and catches a bad id first
On all four surfaces, New Epic and New Feature ask for the id with the rule in words. A bad id is refused right there, before the title is asked. The rule comes from the snapshot, and `ws act` still refuses as it does now.

### R4: A warning that comes with a successful write is shown as a warning
When `ws act` succeeds with more than one line, each surface shows the first line as the result and the rest as a warning: for example, the placeholder warning after moving a spec to planned.

### R5: The small defects are fixed
- The web UI's feature page says "Implemented by" once per implementer.
- The schema's `statusChoices` description names `ws act epic-status`.
- `/api/act` refuses fields that belong to the other kind of action, with the CLI's wording.
- `ui/vscode/package-lock.json` carries the extension's version.

### R6: The JetBrains review test no longer flakes
`ReviewViewTest.testABinaryFileOpensNoDiffAndSaysSo` passes 10 runs in a row.

### R7: Proved on the real surfaces, and recorded
R1 to R4 are seen by hand on the surfaces they touch. `docs/decisions/0026-epic-followups.md` records what was built and what was seen.

## Traps

### T1: The pane's confirm reads the latest snapshot at Confirm, and the poll keeps replacing it
`confirmAct` (`ui/mod/hooks/register.tsx:118-127`) passes `snap.revisions` from the `snapshot` atom at the moment Confirm is pressed. `tick` (`register.tsx:264-282`) re-snapshots every 3 s while the confirm is open, so the revisions are always fresh. `Confirm` (`ui/mod/types/index.d.ts:48`) has no field to pin them in, and `runAct` (`ui/mod/hooks/data.ts:34-45`) takes them as a separate argument.

Do instead:
- give `Confirm` a `revisions: { registry, tasks }`, taken from the snapshot when `ask` opens the confirm (`register.tsx:356`);
- make `runAct` read the revisions from the confirm;
- bump the `view` atom's shape tag (`view-7` to `view-8`, `register.tsx:50`), because a stored Confirm without revisions must not load;
- have `ConfirmBox` (`ui/mod/hooks/views/health.tsx:86`) show the same "changed since this opened" line that `EpicConfirmBox` gets from `moved` (`register.tsx:383-387`).

`expect-tasks` pins only the workstream's own queue hash, `revisions.tasks[ws]`.

### T2: Pane case tests match by a bare `C<n>:` prefix across the whole run
`tests/test_mod_files.py:133-149` (`EpicsCaseTests.run_case`) looks for `^(pass) C1: ` anywhere in one `claude plugin test` run. A new pane test named `C1: …` would satisfy, or fail, EV-05's cases. Name the new pane tests with a task-scoped prefix (`EF03-C1: …`), and link them through a new class that matches that prefix.

### T3: There are two watch lists, and the tests pin both exactly
- `watch` (`src/workstream/snapshot.py:416`) is what the pane polls by mtime.
- `refresh` (`snapshot.py:458`) is what VS Code (`ui/vscode/src/watch.ts:21`), IntelliJ (`Workstreams.kt:288`) and `ws serve` (`serve.py:78`) watch.

Neither names the epics folder, so both need it. Three tests assert the exact lists and must change on purpose: `tests/test_snapshot.py:269-276`, and `:779-781` (`test_watch_stays_as_it_was`, which from 1d7e275 means only that `watch` didn't gain git paths).

A missing index or folder is harmless:
- the pane reads mtime -1 (`register.tsx:256`);
- `os.walk` yields nothing (`serve.py:66`);
- IntelliJ skips a path it can't find (`Workstreams.kt:295`).

So add them even when there is no index yet. The first `epic-new` commits, which moves the watched git refs.

### T4: The web UI's redraw in 0025 came from git, not from epics.json
`ws serve` watches the git refs, and the 0025 stale check was a shell commit. An uncommitted edit to `epics.json` redraws nothing today on any surface. Tests and the proof must use an edit that doesn't move git.

### T5: The id rule has two homes, and the snapshot's version must not move
- The pattern is `registry.ID_RE` (`src/workstream/registry.py:45`, `^[a-z][a-z0-9_-]*$`).
- The words are in `epics.parse_ref`'s message (`src/workstream/epics.py:94-95`).

Expose both from one place, and keep `parse_ref`'s message byte-identical: tests and 0025 quote it.

Python's `$` matches before a trailing newline and JavaScript's doesn't, so surfaces trim before they check.

Don't bump `SNAPSHOT_VERSION`: the pane refuses anything but 1 (`ui/mod/hooks/data.ts:124`). Instead:
- the new field is additive, and the schema needs it, because the schema has `additionalProperties: false`;
- a surface given no `idRule` asks as it does today, with no early check.

### T6: The warning is on stdout, not stderr, and only `epic-status` makes one
`act.act_epic` returns `line\nwarning` (`src/workstream/act.py:368-369`), only for a move to planned or done. `epic-new` never warns, since a new spec is proposed. EV-07's "goes to stderr" guess came from an `epic-new`.

Each surface shows stdout as one message, and a one-line toast or notification may drop or flatten the second line:
- pane: `$.ui.toast(line)` (`register.tsx:209`);
- VS Code: `showInformationMessage(text)` (`ui/vscode/src/extension.ts:175`);
- web UI: `setFlash('good', result.line)` (`src/workstream/assets/web/app.js:109`);
- IntelliJ: a notification.

### T7: The stray-flag check lives in the CLI, and D010 forbids a second copy in serve.py
`cli.cmd_act` (`src/workstream/cli.py:1232-1252`) refuses epic flags on a workstream action, and workstream flags on an epic action. `serve._post` (`serve.py:423`) and `_act_epic` (`serve.py:440`) ignore them instead. epic_views D010 rejected re-checking flags in `serve.py`, because the two copies would drift.

Do instead: move the check into `act`, as one function that both callers use. Each caller passes its own names (`--ref` from the CLI, `ref` from the web), and the CLI's message stays as it is.

### T8: The flake is a tree reload, and expanding more was already tried
`ReviewViewTest.file()` (`ui/jetbrains/src/test/kotlin/dev/workstream/jetbrains/ReviewViewTest.kt:134-139`) throws "no row for …". EV-08's failure at line 138 was this throw. 4f22b82 (2026-12-08) made it expand until no row was collapsed, and the test failed again on 2026-12-09.

So the tree reloads between expanding and reading. Wait for the row (`waitFor`, as `done()` does), or for the panel's reload to settle. Don't expand more, and don't change `ReviewView` unless the reload itself turns out to be a bug.

### T9: The package-lock's version is in two places, and npm install would churn it
`ui/vscode/package-lock.json:3` and `:9` say 0.2.0. Edit both to the package's version by hand. Don't run `npm install`. `npm ci` doesn't check the root version, so a test has to (`tests/test_vscode_files.py`).

### T10: Each surface's version is bumped once per change
- pane: `ui/mod/.claude-plugin/plugin.json`
- VS Code: `ui/vscode/package.json`, with the lock
- IntelliJ: `ui/jetbrains/build.gradle.kts:12`

All three are at 0.3.0. Each surface goes to 0.3.1 in its last task here: EF-04 for the pane, EF-06 for VS Code and EF-07 for IntelliJ.

## Design

### D-PIN: The pane's Confirm carries its revisions
`Confirm` becomes `{ action, task, revisions: { registry, tasks } }`, filled when `ask` opens it. `runAct(…, confirm)` sends `confirm.revisions`, and `confirmAct` no longer reads the snapshot for them. `ConfirmBox` takes a `moved` prop, computed in the render as the epic confirm's is, and shows "changed since this opened; ws act will refuse it".

Tests in a new `ui/mod/tests/confirm.test.tsx`, modelled on the C3 pinned test in `ui/mod/tests/epics.test.tsx:163-179`:
- change `world.revisions` and advance the clock while the confirm is open;
- assert that the argv carries the old hashes, and that the moved line shows.

Rejected: re-reading the revisions at Confirm and comparing, which is the bug.

### D-WATCH: The epics index joins `watch`, and the epics folder joins `refresh`
- `watch_paths` adds `epics.index_path(project)` after the registry.
- `refresh_paths` adds `{path: <epics folder>, recursive: true}`, so specs count too.

The surfaces already follow these lists, so no UI code changes. Tests in `tests/test_snapshot.py`:
- the exact lists;
- a project with no epics folder;
- `ws serve`'s fingerprint changing on an uncommitted index edit (`tests/test_serve.py`).

### D-IDRULE: The snapshot carries the id rule; each surface asks with it and checks it first
- `epics.ID_RULE` holds the words, and `parse_ref` builds its message from it, unchanged.
- The snapshot gains `"idRule": {"pattern": registry.ID_RE.pattern, "text": epics.ID_RULE}`, added to the schema and described there.

Each surface puts the text in the id question and checks the trimmed answer with the pattern:
- **Pane:** asks again, with the rule, up to the same Cancel/Not now exits.
- **VS Code:** `validateInput` on the input box.
- **IntelliJ:** an `InputValidator` on the dialog.
- **Web UI:** an inline error in the dialog, with Confirm disabled.

With no `idRule`, each asks as it does today. `ws act` still refuses as now.

### D-WARN: First line is the result, later lines are warnings
On a successful act, each surface splits stdout on newlines:
- **Pane:** toasts the first line, and keeps the rest on screen in the warning colour until the person leaves the screen, as a refusal stays.
- **VS Code:** `showInformationMessage(first)`, then `showWarningMessage(rest)`.
- **IntelliJ:** an INFORMATION notification, then a WARNING notification.
- **Web UI:** a good flash for the first line, and a warn flash for the rest.

Tested per surface with a stubbed act that returns two lines.

### D-STRAY: One misplaced-field check in act
`act.check_misplaced(action, given: dict[str, object])` refuses any name in `given` with a non-None value that the action's kind doesn't take, in today's wording "`<names>` applies only to <kind> actions, not <action>". The CLI passes flag names, and serve passes body field names. A 409 carries the text.

Tests:
- `tests/test_act.py` for the function;
- `tests/test_serve.py` for both directions over HTTP;
- the existing CLI tests stay green unchanged.

### D-FLAKE: Wait for the row, not for the expansion
`file()` waits, through `waitFor` with a bound, for the row to be drawn after `expandFully()`. If the reload turns out to come from a second snapshot load the test caused, say so in the evidence.

Proof: the single test run 10 times with `--rerun-tasks`.

### D-PROOF: Seen on the real surfaces
EF-09 builds a sample from a wheel, as 0025 did, with `[epics] required = true`, a spec with placeholders, and a workstream with a claimed task.

The coordinator checks these on the web UI by script and in the in-app browser, and on IntelliJ by screen control as in 0025:
- an id like "My feature" is refused before the title;
- an uncommitted edit to `epics.json` redraws within a few seconds;
- moving the placeholder spec to planned shows the warning.

The owner checks, in the pane:
- the same three;
- a pause confirm left open while a shell commits the registry, which is then refused with HEAD unmoved.

VS Code's redraw is seen in an isolated profile. Its id check and warning are covered by the integration tests, as the owner accepted in 0025.

Results go in `docs/decisions/0026-epic-followups.md`.

## Tasks

| id | title | blocked by | notes |
|---|---|---|---|
| EF-01 | Snapshot: epics watched, id rule, schema wording | | core |
| EF-02 | One misplaced-field check for CLI and /api/act | EF-01 | shares tests/test_serve.py with EF-01 |
| EF-03 | Pane: pin the four older writes' revisions | | foreground (pane tests) |
| EF-04 | Pane: id rule first, warnings kept on screen | EF-01, EF-03 | shares the pane files with EF-03; foreground |
| EF-05 | Web UI: id rule, warnings, Implemented by once | EF-01, EF-02 | |
| EF-06 | VS Code: id rule, warnings, lock version | EF-01 | |
| EF-07 | IntelliJ: id rule and warnings | EF-01 | |
| EF-08 | IntelliJ: the review test's flake | | only the test file |
| EF-09 | Prove it on the surfaces, and the record | all | foreground, needs the owner |

## End-to-end verification

EF-09 runs `make test`, `make test-mod`, `make test-vscode` and `make test-jetbrains` on the merged tree. It then runs the D-PROOF checks on a sample built from a wheel: the owner in the pane, the coordinator on the web UI and IntelliJ, and VS Code's redraw in an isolated profile. It writes 0026 with a table per surface.
