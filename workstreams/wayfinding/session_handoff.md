# Session handoff

**State:** 3/8 done on `main` at `cbfb082`, as of 2026-12-16.

**Just landed:** WF-02 (`cbfb082879`)

**Still in progress:** WF-06 (claude-run)

**Next:** `ws claim --commit WF-04` (phase 3).

**Gotchas:**
- WF-02: - `tasks._verify_errors` (validate time) still applies `[adequacy]` to a ticket's kind; only the
  settle-time `_kind_gate` is exempted here, since `tasks.py` isn't in this task's files.
- The worker rules section of every brief (`protocol.section("worker")`) still mentions
  `ws verify` ("Stop rather than guess when `ws verify` can't pass"); a ticket's finish steps
  don't. C7 checks only the finish section.
