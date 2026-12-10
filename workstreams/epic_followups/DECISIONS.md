# Decisions: Epic views follow-ups

Settled judgment calls, closed unless new evidence shows up. Append, never rewrite. To reverse an entry, add one that supersedes it.

Entry shape: `## Dnnn (YYYY-MM-DD, <who>): <the call>`, then the reason and the rejected alternative, ending **Closed.** or **Open.**

---

## D001 (2026-12-10, user): scope approved

The owner chose all four groups of 0025's open points: the pane's pinned confirms (T9 of epic_views), live redraw on an epics-only change, write feedback (the id rule and warnings on success), and the small fixes (Implemented by twice, the statusChoices wording, /api/act's misplaced fields, the VS Code lock version, and the ReviewViewTest flake). The sample's placeholders and `ws update --files` are notes, not work.
For the id question, the owner chose that every surface states the rule and checks it before asking for the title, with the rule carried in the snapshot so no surface keeps its own copy; ws act still refuses as now.

Approved by user on 2026-12-10. **Closed.**

## D002 (2026-12-10, EF-01): `idRule` is in the schema's properties but not in its `required`

`ws snapshot` always writes it, and C4's tests assert that it is there. Making it required broke the hand-built snapshots in tests/test_schema.py. It would also reject a snapshot from an older `ws`, and T5 says such a snapshot is still valid at version 1 and that a surface without `idRule` asks as it does today. `tests.test_schema.SchemaAgainstCodeTests.test_the_id_rule_is_described_and_optional` pins this.
Rejected: listing `idRule` in `required` and updating every hand-built snapshot fixture. **Closed.**

## D003 (2026-12-10, EF-01): The epics folder comes right after the registry in `refresh`

The order is registry, epics folder, the workstream folders, then git. Likewise `watch` is the registry, the index, then the workstream's files. The plan says only "adds", so this order is now pinned by the tests.
Rejected: putting the folder after the workstream folders. **Closed.**

## D004 (2026-12-10, EF-08): Wait for the row without reproducing the failure first

I could not reproduce the flake: 20 isolated runs and 3 full-suite runs all passed. That includes 10 isolated runs under CPU load, all with logging on. So the change follows D-FLAKE as planned: wait for the row, bounded, after one `expandFully()`, and don't expand more. If the row never shows, the new failure message prints the outline with any loading row by its text. Before, a loading row would have hit `drawn()`'s `as ReviewDescriptor` cast. The next failure, if one comes, will therefore show the tree's state at that moment. Rejected: also re-expanding inside the wait, because the plan says expanding more was already tried. Rejected: changing `ReviewView`, because none of the runs showed the reload to be a bug. **Closed.**

## D005 (2026-12-10, EF-02): check_misplaced classifies a name by normalising it, not by a per-caller table

`--expect-epics` and `expectEpics` both become `expectepics` (strip leading dashes, drop hyphens, lowercase) and are looked up in act's two field sets, so each caller passes only its own names and the refusal quotes them as given. Names neither kind owns (the workstream, expectRegistry, action) are not judged, so serve passes the whole body.
Rejected: having each caller pass a name-to-field map, which would put a second copy of the field lists in serve.py (D010). **Closed.**

## D006 (2026-12-10, EF-02): serve runs the check inside the existing try, after its 400 shape checks

So a misplaced field with a malformed own field still gets the 400 first; a misplaced field otherwise gets the 409 before any act call.
Rejected: running it before the shape checks. **Closed.**

## D007 (2026-12-10, user): EF-03 also changes views/task.tsx and views/detail.tsx

Changes: EF-03.

Confirm now carries pinned revisions (D-PIN); those two views type their write buttons with Confirm and pass only action and task, so their onAct type moves to the new ActRequest. Rejected: leaving their types wrong (no gate runs tsc on the pane), or blocking EF-03. **Closed.**

## D008 (2026-12-10, EF-03): `moved` compares only this workstream's tasks hash, not every workstream's

C3's test also moves another workstream's queue first and asserts no moved line, since `--expect-tasks` pins only `revisions.tasks[ws]` (T1). Rejected: comparing the whole `tasks` map, which would warn about a change ws act does not refuse. **Closed.**

## D009 (2026-12-10, EF-03): The pinned `tasks` hash is a string, empty when the snapshot has none

Keeps runAct's old behaviour of sending no `--expect-tasks` when there is no hash. Rejected: `string | null`, which adds a second empty state to compare in `moved`. **Closed.**

## D010 (2026-12-10, EF-05): The new-epic box's fields moved from app.js to epics.js as `confirmFields`

So the id check can be rendered and exercised in a Node test; app.js has top-level side effects (EventSource, window listeners) and can't be imported there. Behaviour is otherwise unchanged. Rejected: keeping it in app.js and testing only pure helpers plus source text. **Closed.**

## D011 (2026-12-10, EF-05): An empty id with a rule keeps Confirm off but shows no error

The error appears only once something is typed, so a freshly opened box doesn't open on a red line; the rule's words show under the id from the start. Rejected: showing the error on an empty box. **Closed.**

## D012 (2026-12-10, EF-05): Later lines form one warn note, under the good one, dismissed together

`state.flash` becomes a list of notes; the first carries Dismiss, which clears both. Multiple warning lines stay on separate lines in one note. Rejected: one note per line. **Closed.**

## D013 (2026-12-10, user): EF-07 also changes Workstreams.kt and Text.kt

Changes: EF-07.

Every act notification is raised in Workstreams.kt and every input dialog is built in Text.kt, so splitting a success into information and warning lines, and refusing a bad id in the dialog, can only be done there. Rejected: leaving EF-07 blocked. **Closed.**

## D014 (2026-12-10, EF-06): The id box's check travels as `TextAsk.validate`, and the command checks the answer again

`nativeUi.text` passes `ask.validate` to `showInputBox`'s `validateInput`, so the native box can't return a bad id. The integration test swaps the Ui for a stub, which can return anything. So `epicWrite` runs the same check on the answer and stops before the title if the check fails. The stub records what `validate('My feature')` says, and that is how C1 sees the validation message. The check is built from the pinned snapshot's `idRule` (`idAsk(idRuleOf(snapshot), parent)`); the extension keeps no copy of the rule. Rejected: a regex constant in the extension, which the scope rule forbids; checking only in `nativeUi`, which no test could reach. **Closed.**

## D015 (2026-12-10, EF-06): Warnings are recorded in a new `Api.warned`, and still in `shown`

`Recorder.say` now takes `error?: boolean | 'warning'`. A warning goes to `shown` like every message, and also to `warned`, so the integration test can tell a warning from information. A refusal stays one error message, whatever its lines. The pause/resume/sync/unclaim writes use the same split (`actSaid`) as the epic writes. Rejected: a second `say`-like callback on the Recorder. **Closed.**

## D016 (2026-12-10, EF-06): Case names are prefixed `EF06-`

`menus.test.ts` and `suite.ts` already use `C1:` and `case C1 ok` for epic_views EV-07's cases, so these cases use `EF06-C1:` and `case EF06-C1 ok`, and the Python test classes match on those names. The integration suite now runs once per test process (`integration_output()`), shared by the EV-07 and EF-06 classes. Rejected: renaming EV-07's cases. **Closed.**

## D017 (2026-12-10, EF-07): The id rule is read from the service's latest snapshot, not a new data key from the Epics tab

New Feature and New Epic read `Snapshots.idRule(Workstreams.of(project).snapshot)`. This is the same snapshot the confirm already reads for its branch and its "moved" line. The rule doesn't vary between drawn and latest in any way that matters, and `ws act` still judges. So `EpicsView.kt` was left unchanged, though the brief listed it.
Rejected: an `EPIC_ID_RULE` data key set alongside `EPIC_DRAWN`. A context that left it out, as WsActionsTest's does, would silently lose the check. **Closed.**

## D018 (2026-12-10, EF-07): The split and the id check live in two files the brief didn't list

`Workstreams.kt` is where `act` and `actEpic` notify, so the D-WARN split is there (`notifyActed`), and it applies to both the workstream writes and the epic writes. `Text.kt` is where every input dialog is built: `Text.ask` gained an optional `refuse`, and its validator is now an `InputValidatorEx`, so the dialog shows the rule as its error text. `ui/jetbrains/README.md` also gained two bullets.
Rejected: building a second input dialog in WsActions.kt outside Text.kt. That would break the rule that every dialog message is built in Text.kt (tests/test_jetbrains_files.py checks this). Workstreams.kt has no alternative: `act` and `actEpic` raise their notification there.
Settled by D013, which adds both files to EF-07's. **Closed.**

## D019 (2026-12-10, EF-07): Each later line is its own WARNING notification

D-WARN names "a WARNING notification". `act` only ever adds one line today, so that gives exactly one. If more ever came, one notification per line keeps each readable. Joining them in one body would flatten them, because notification HTML drops newlines.
Rejected: one WARNING holding all later lines joined. **Closed.**

## D020 (2026-12-10, EF-04): The warning is cleared with the refusal, by the same moves

Leaving a page, opening an epic page, or asking for another write clears both; the poll's redraw keeps it (C4 checks both). Rejected: a separate dismiss button, which the pane's refusal line doesn't have either. **Closed.**

## D021 (2026-12-10, EF-04): A rule whose pattern JS can't compile means no early check

The id is then asked as with no `idRule`, and ws act still refuses a bad one. Rejected: refusing every id, which would lock the person out over a CLI/pane mismatch. **Closed.**

## D022 (2026-12-10, EF-09): The pane checks were driven by the coordinator in the terminal surface, not seen by the owner in the desktop app

The owner asked for the pane testing to be driven automatically. Screen control can't reach the Claude desktop app, so Claude Code's terminal surface was driven under tmux (installed with the owner's OK), with the same 0.3.1 pane read from `ui/mod`; the owner answered only the folder trust prompt. The four results match item 2 as written. Rejected: handing the checks back to the owner, which they declined. **Closed.**

## D023 (2026-12-10, EF-09): IntelliJ's redraw is recorded as seen with a gap, not as failed

Three of four uncommitted changes redrew without a refresh, slower than the other surfaces; one revert made while the New Feature dialog opened was missed until Refresh. A stale write is still refused. 0026 lists it under Left open rather than stopping the record. Rejected: blocking EF-09 on running the miss down, which is new work in `Workstreams.kt`. **Closed.**
