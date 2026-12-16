# Session handoff

**State:** 4/10 done on `main` at `0eb6a99`, as of 2026-12-16.

**Just landed:** RL-02 (`0eb6a99b18`)

**Next:** `ws claim --commit RL-05` (phase 2).

**Gotchas:**
- RL-02: - `docs/decisions/0022-acceptance-cases.md` now describes the base run and its limit (a linked test from a file outside `[cases] tests` isn't laid on top, and on the base absent fails like red).
- `docs/rule-map.md` could gain a row, left out as outside this task's files: `| new | A case's linked test fails on the base with only the branch's test files laid on top, or passes there for a case that holds | code | verify.run_base |`, after the `tasks.missing_cases` row.
- This repo's own `[cases] tests` isn't set by this task, so its base run is off here until the config change the workstream plans.
