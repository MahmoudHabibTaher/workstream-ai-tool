# Session handoff

**State:** 3/10 done on `main` at `156d3b3`, as of 2026-12-16.

**Just landed:** RL-04 (`156d3b3a6d`)

**Still in progress:** RL-02 (coordinator)

**Next:** Nothing is ready: see the blocked tasks below, or anything still in progress.

**Gotchas:**
- RL-04: - Refusals live in `<git common dir>/workstream/runs/<ws>/_settle/refusals.jsonl` (via `verify.runs_dir(project, ws, "_settle")`). That name can't clash with a real task's runs because `_clean_up` only removes the landed task's own dir, but a task actually named `_settle` would share it.
- `ws retro --json` has no schema under the repo's schemas, the same as `ws review --whole`. Add one if a UI is to read it (not in scope here).
- The docs and the ws-retro skill don't mention `ws retro` yet. They belong to other tasks in this workstream.
