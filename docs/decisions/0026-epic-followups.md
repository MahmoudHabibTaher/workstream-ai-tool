# 0026: epic follow-ups close what 0025 left open

Workstream `epic_followups`, 2026-12-10. [0025](0025-epic-views.md) put epics on every surface and left a list open. This workstream closes the four groups the owner chose (D001): the pane's unpinned confirms, live redraw on an epics-only change, write feedback (the id rule asked first, and warnings kept as warnings), and the small fixes. Every write still goes through `ws act`, which stays the judge.

## What changed

- **Snapshot** (EF-01). Adds `idRule: {pattern, text}`, from `registry.ID_RE` and the new `epics.ID_RULE`, whose words `parse_ref` still uses byte for byte. It is optional in the schema, so a snapshot from an older `ws` stays valid at version 1 and a surface given none asks as before (D002). The epics index joins `watch`, and the epics folder joins `refresh` right after the registry (D003). The `statusChoices` description now names `ws act epic-status`.
- **Misplaced fields** (EF-02). One check, `act.check_misplaced`, refuses a workstream field sent with an epic action and the reverse, for the CLI and for `/api/act`. It sorts a name by normalising it, so `--expect-epics` and `expectEpics` count as one field (D005). In `ws serve` it runs after the existing 400 shape checks (D006).
- **Pane: pinned confirms** (EF-03). Pause, resume, unclaim and sync now pin the registry hash and the workstream's own tasks hash when the confirm opens, as the epic writes did, and the box says when either has moved since (R1, D008, D009). `views/task.tsx` and `views/detail.tsx` changed to match, by the owner's call (D007).
- **Pane: id rule and warnings** (EF-04). The id question states the snapshot's rule and asks again on a bad id before the title. A success toasts its first line and keeps the rest on screen in the warning colour until the page is left (D020, D021). Version 0.3.1.
- **Web UI** (EF-05). The id field shows the rule, and a bad id gets an inline error with Confirm disabled (D010, D011). A success's later lines form one warning note under the result (D012). "Implemented by" shows once.
- **VS Code** (EF-06). The id box validates against the snapshot's rule, and the command checks the answer again (D014). Later lines go to `showWarningMessage` (D015). Version 0.3.1, lock included.
- **IntelliJ** (EF-07). The id dialog refuses a bad id with the rule, and later lines are a WARNING notification each (D017, D019). The split and the check live in `Workstreams.kt` and `Text.kt`, by the owner's call (D013, D018). Version 0.3.1.
- **Flaky review test** (EF-08). `ReviewViewTest` waits, bounded at 30 s, for the row to be drawn. The flake did not reproduce in 20 runs alone and 3 full-suite runs, so the cause is inferred, not seen (D004).

## What was seen

The sample (D-PROOF) was built from a wheel: `ws` 0.2.0 built from the merged tree and installed in a clean venv, in a project with `[epics] required = true`. It has epic `views` with feature `tree`, both with template placeholders in their specs, and workstream alpha, active, with task A-01 claimed. Each surface ran on its own clone, from the `sample-start` tag (`cde38af`). The redraw edit changed a title in `epics/epics.json` without committing; `git status` showed only that file modified and HEAD stayed at `cde38af`.

| Check | CLI (`ws act`) | Web UI | VS Code | IntelliJ | Pane (terminal) |
|---|---|---|---|---|---|
| Id rule stated, "My feature" refused before the title | refused: "ids are lower-case letters, digits, - or _, starting with a letter" | rule under the id field; "Not a valid id: …" inline, Confirm disabled | integration test | rule in the dialog; field red with the rule, OK disabled | rule in the id question; "My feature" asked again with "'My feature' is not a valid id: …", no title asked, nothing committed |
| Uncommitted `epics.json` edit redraws | n/a | within 4 s | edit and revert each within 4 s | 3 of 4 changes within 5–15 s; one revert missed until Refresh (see Left open) | edit and revert each within 2–4 s |
| Placeholder warning after setting planned | second stdout line after `committed e21b017 … epic-status planned` | `committed 393f289 …` then the warning in amber | integration test | INFORMATION `committed 20cfe63 …`, then a WARNING with the placeholders | toast `committed b1eebdb …`; the warning stays in the pane in the warning colour through the poll and clears on Back |
| Pause confirm refused after a shell commits the registry, HEAD unmoved | n/a | n/a | n/a | n/a | confirm said "changed since this opened"; Confirm refused "stale view: the registry changed …"; HEAD stayed on the shell commit `1e3ad0b`, tree clean |

How each was seen:

- **CLI and web UI.** By script, and in the in-app browser against `ws serve` on its own clone.
- **IntelliJ.** By screen control in a sandbox IDE (`runIde`) carrying the 0.3.1 plugin. The sandbox first stalled on the project trust check, whose dialog never showed; the sample's path was added to the sandbox's trusted paths and the IDE relaunched. Typing the id was possible because the sandbox runs as its own process, not the installed IDE.
- **VS Code.** The redraw was seen in an isolated profile with the 0.3.1 `.vsix`. The id check and the warning are covered by the integration tests, as the owner accepted for VS Code in 0025.
- **Pane.** Driven by the coordinator, at the owner's request, in Claude Code's terminal surface (2.1.316) rather than the desktop app, whose window screen control can't reach. Claude Code ran in a 150×50 tmux session on the pane's clone; the owner accepted the folder trust prompt, and the coordinator then sent `/workstreams`, mouse clicks on the pane's buttons, and the answers to its id question, reading the screen back with `tmux capture-pane`. The pane is the installed 0.3.1 read from `ui/mod`. This is the first time the terminal surface has been driven on a real screen (0010 left it to the harness).

`make test` (1577 tests, 6 skipped), `make test-mod` (62 pass), `make test-vscode` and `make test-jetbrains` pass on the merged tree.

## Left open

- **IntelliJ's redraw is slow and missed once.** Changes to `epics.json` redrew in 5–15 s, not the few seconds the other surfaces take. One revert, made while the New Feature dialog was opening, never redrew until Refresh was pressed. A later edit and revert both redrew. The VFS watch and its debounce are in `Workstreams.kt`; whether a modal dialog drops the reload was not run down. A stale write is still refused, so this costs a refresh, not a wrong commit.
- **The flaky review test's cause is unproven** (EF-08, D004). The bounded wait fixes the likely cause; the test helper `drawn()` still casts every row, so another test reading a row still loading would fail with a ClassCastException rather than an assertion.
- **The pane can't be typechecked here.** `ui/mod/tsconfig.json` extends `.claude-plugin/types/tsconfig.json`, which isn't in the checkout. No gate runs tsc on the pane; EF-03's and EF-04's types were checked by reading and by the tests. `claude plugin validate` caught one undeclared atom in EF-04.
- **Placeholders in the sample.** Still unfilled, as in 0025, so `ws validate` fails on the sample from the start. Out of scope here (D001).
- **`ws update --files` landed outside a task** in 0025's run; it stays a note, not work (D001). This run used it under D007 and D013 with `--because`.
