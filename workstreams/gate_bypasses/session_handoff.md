# Session handoff

**State:** 7/7 done on `main` at `139e669`, as of 2026-12-04.

**Just landed:** GB-07 (`139e6691ff`)

**Next:** The queue is finished; `ws close` closes the workstream.

**Gotchas:**
- GB-07: - `docs/decisions/0008-agent-adapters.md:40` and agent_adapters D007 still describe `ws update` refusing a commit that isn't on the integration branch, a check GB-01 removed. 0008 is outside this task's files, and scope blocks in this repo, so 0023 records that they're out of date instead.
- The installed `ws` runs the main checkout's code. A branch that changes config keys or skill assets must verify with `PYTHONPATH=<worktree>/src` until it lands (GB-04, GB-05). 0023 lists it.
- The `reports/` file named in D001 isn't in this checkout, so the GSD Core items in 0023 are taken from the plan's out-of-scope list.
