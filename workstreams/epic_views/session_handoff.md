# Session handoff

**State:** 5/10 done on `main` at `3ef3d5f`, as of 2026-12-09.

**Just landed:** EV-06 (`3ef3d5fee2`)

**Still in progress:** EV-08 (coordinator)

**Open decisions:**
- D018: a null shown status falls back to the stored status, then `unknown` (waiting: EV-07, EV-10)

**Next:** `ws claim --commit EV-05 EV-07` (phase 2).

**Gotchas:**
- EV-06: - The view's empty-state message is set with `TreeView.message` (from `EPICS_EMPTY` in logic/epics.ts), because a `viewsWelcome` entry can't take its text from the logic module. With no project the view shows the usual no-project welcome.
