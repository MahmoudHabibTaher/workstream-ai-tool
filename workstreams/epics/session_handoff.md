# Session handoff

**State:** 3/9 done on `main` at `621254a`, as of 2026-12-08.

**Just landed:** EP-04 (`621254a4c0`)

**Still in progress:** EP-03 (coordinator)

**Open decisions:**
- D017: The hook denies every file under the epics folder, on any branch (waiting: EP-05, EP-07, EP-09)

**Next:** `ws claim --commit EP-08` (phase 4).

**Gotchas:**
- EP-04: - `src/workstream/cli.py` `cmd_commit` should pass `gates.epics_rel(project)` as the last argument to `gates.tracking_violations`, so `ws commit` refuses an epics change at commit time rather than at settle.
- `snapshot.tracking_owner` (used by the health findings, `ws act` and launch) still knows only the registry and workstream folders, so a dirty epics path appears in `git_facts()["dirtyTracking"]` but raises no `dirty-tracking` finding and blocks no `ws act`. Left as is: mapping it to the registry's owner would block every `ws act` while spec text is being edited on the integration branch.
- `ws protocol files` rows for `epics.json` and the spec files (D-GUARD) belong to EP-07, whose files include `PROTOCOL.md`.
