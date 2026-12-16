# Session handoff

**State:** 2/8 done on `main` at `840cb21`, as of 2026-12-16.

**Just landed:** WF-01 (`840cb21d92`)

**Next:** `ws claim --commit WF-02 WF-06` (phase 2).

**Gotchas:**
- WF-01: - The settle-time half of T2 (`gates.verification_gates` and `gates._scope_gate`) is untouched here: the plan gives `gates.py` to another task, so a decide ticket still can't settle under blocking gates until that lands.
- `_verify_errors` still applies `[adequacy]` to a ticket's kind; no shipped adequacy key is a ticket kind, but a project mapping `task` to a command would demand verify on decide tickets.
