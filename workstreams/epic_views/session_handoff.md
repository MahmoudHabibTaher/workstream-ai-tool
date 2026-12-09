# Session handoff

**State:** 9/10 done on `main` at `8251153`, as of 2026-12-09.

**Just landed:** EV-05 (`825115323d`)

**Next:** `ws claim --commit EV-10` (phase 3).

**Gotchas:**
- EV-05: - **T9's known gap is unchanged:** the pane's existing four writes (pause, resume, unclaim, sync) still send the latest snapshot's revisions from `confirmAct`, not the ones held when the confirm opened. This was out of scope.
- **Schema wording:** the `statusChoices` description in `schema/snapshot.schema.json` still names `ws epic status`, not `ws act epic-status` (carried over from EV-02).
