# Session handoff

**State:** 4/8 done on `main` at `6296fa7`, as of 2026-12-16.

**Just landed:** WF-06 (`6296fa73fa`)

**Still in progress:** WF-04 (claude-run)

**Next:** Nothing is ready: see the blocked tasks below, or anything still in progress.

**Gotchas:**
- WF-06: - `check_wayfind` reads the tier from the registry row (`workstreams.json`), not from the queue.
- A real `make eval AGENT=claude-code SCENARIOS=wayfind` depends on WF-02's ws-wayfind skill being able to chart headless from this prompt; it was not run here (R9 belongs to a later task).
