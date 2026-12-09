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
