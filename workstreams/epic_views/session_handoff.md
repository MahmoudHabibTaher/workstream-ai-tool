# Session handoff

**State:** 3/10 done on `main` at `29edea5`, as of 2026-12-09.

**Just landed:** EV-03 (`29edea597b`)

**Next:** `ws claim --commit EV-04 EV-05 EV-06 EV-08` (phase 2).

**Gotchas:**
- EV-03: - The workstream-action path of /api/act still ignores epic-only body fields (`ref`,
  `expectEpics`, ...) rather than refusing them as the CLI does under D007. Left as is (not in
  this task's acceptance).
