# Session handoff

**State:** 5/9 done on `main` at `a82c00d`, as of 2026-12-10.

**Just landed:** EF-05 (`a82c00dd38`)

**Still in progress:** EF-06 (coordinator), EF-07 (coordinator)

**Next:** `ws claim --commit EF-04` (phase 2).

**Gotchas:**
- EF-05: - The Node tests use `EF05-C1`..`EF05-C4` names because `C1`..`C4` were already taken by the Epics screen's cases, and `run_case` matches on `^<name>: `.
- `ui/web/README.md` was updated to describe the id rule, the warning and "Implemented by" once.
