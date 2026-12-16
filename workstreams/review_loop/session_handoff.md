# Session handoff

**State:** 9/10 done on `main` at `7c104ca`, as of 2026-12-16.

**Just landed:** RL-09 (`7c104cac27`)

**Open decisions:**
- D027: Claude Code is installed without the edit hook, as before (waiting: RL-10)

**Next:** `ws claim --commit RL-10` (phase 3).

**Gotchas:**
- RL-09: - `ws adapt claude-code` with neither flag keeps the last hook setting from adapters.json, so a single `--hook` run sticks until `--no-hook` is given.
