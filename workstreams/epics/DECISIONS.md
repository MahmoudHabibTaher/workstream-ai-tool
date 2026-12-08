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
