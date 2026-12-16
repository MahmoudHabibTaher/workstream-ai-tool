# Session handoff

**State:** 8/10 done on `main` at `34cbaee`, as of 2026-12-16.

**Just landed:** RL-08 (`34cbaeeea1`)

**Next:** `ws claim --commit RL-09` (phase 3).

**Gotchas:**
- RL-08: - The cases-red scenario sets `worker=False` and its setup claims D-1 itself, after committing a passing test on trunk, so the test is on the task's base (the usual worker setup claims before any setup runs).
- R10 (a real `make eval AGENT=claude-code` with the three new scenarios, costs recorded) is not run here: a worker doesn't spend on real agents.
