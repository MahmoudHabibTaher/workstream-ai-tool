# Session handoff

**State:** 7/10 done on `main` at `5119f7f`, as of 2026-12-09.

**Just landed:** EV-09 (`5119f7f206`)

**Still in progress:** EV-07 (coordinator)

**Next:** `ws claim --commit EV-05` (phase 2).

**Gotchas:**
- EV-09: - The list popup (`EpicChooser`) is replaced in tests, since a JBPopup waits for a person; the
  real popup is only exercised by the owner's hand check (D001).
- `schema/snapshot.schema.json`'s `statusChoices` description still names only `ws epic status`
  (carried from EV-02).
