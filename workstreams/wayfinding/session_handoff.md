# Session handoff

**State:** 6/8 done on `main` at `6815a5c`, as of 2026-12-16.

**Just landed:** WF-05 (`6815a5ca00`)

**Next:** `ws claim --commit WF-07` (phase 5).

**Gotchas:**
- WF-05: - `ws adapt claude-code --check` and `ws adapt copilot-cli --check` both fail in this worktree, and did before this change: ws-epic, ws-feature and ws-plan are stale, and ws-wayfind is missing under `.claude/skills` and `.github/skills`. R8 needs `ws adapt` to be run and committed. The files aren't in this task's list, so I left them alone.
- `ws status` and `ws list` don't print a workstream's tier, so a coordinator following ws-run has to learn that a workstream is decide-tier some other way (the registry, or the PLAN's Destination). Changing those commands is outside this task's files.
