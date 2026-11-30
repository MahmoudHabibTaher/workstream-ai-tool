# Session handoff

**State:** 4/7 done on `main` at `1c0972b`, as of 2026-11-30.

**Just landed:** PQ-04 (`1c0972b5c5`)

**Next:** `ws claim --commit PQ-05` (phase 2).

**Gotchas:**
- PQ-04: - The plain path (no `--commit`) prints `D00n; commit it and the queue` when it released something, followed by `released: ...`.
- The stuck listing in `ws wave` now shows `awaits D002` in place of `needsUserDecision` for a task that awaits something. A bare flag still shows `needsUserDecision`.
