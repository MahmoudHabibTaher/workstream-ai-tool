# Session handoff

**State:** 1/8 done on `main` at `c0bf042`, as of 2026-12-16.

**Blocked:**
- WF-01: the work is done and verified, but `make test` needs `decide` in the tier enums of schema/tasks.schema.json and schema/registry.schema.json, which are outside the task's files, so the scope gate fails; the coordinator must add both paths to WF-01's files, see P4; evidence on task/wf-01

**Next:** Nothing is ready: see the blocked tasks below, or anything still in progress.

**Gotchas:**
- WF-01: - The settle-time half of T2 (`gates.verification_gates` and `gates._scope_gate`) is untouched here: the plan gives `gates.py` to another task, so a decide ticket still can't settle under blocking gates until that lands.
- `_verify_errors` still applies `[adequacy]` to a ticket's kind; no shipped adequacy key is a ticket kind, but a project mapping `task` to a command would demand verify on decide tickets.
