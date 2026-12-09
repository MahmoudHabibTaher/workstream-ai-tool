# Session handoff

**State:** 6/10 done on `main` at `0171a23`, as of 2026-12-09.

**Just landed:** EV-08 (`0171a23a68`)

**Open decisions:**
- D018: a null shown status falls back to the stored status, then `unknown` (waiting: EV-07, EV-10)

**Next:** `ws claim --commit EV-05 EV-07 EV-09` (phase 2).

**Gotchas:**
- EV-08: - T14's flake happened again. On the first `ws verify` after the D013 unblock, `make test-jetbrains` failed with `ReviewViewTest > testABinaryFileOpensNoDiffAndSaysSo FAILED` / `java.lang.AssertionError at ReviewViewTest.kt:138` (93 tests, 1 failed). That test is outside this task's files. The rerun passed: `PASS test`, `PASS make test-jetbrains`, `PASS cases 4/4`, `OK`.
- EV-09 will need `revisions.epics` in `Snapshots.revisions`/`Revisions` so that its confirm can pin it. This task left that out because it makes no writes.
