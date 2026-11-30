# Session handoff

**State:** 7/7 done on `main` at `8bba89f`, as of 2026-11-30.

**Just landed:** PQ-07 (`8bba89ffc9`)

**Next:** The queue is finished; `ws close` closes the workstream.

**Gotchas:**
- PQ-07: - `ws` on PATH runs the main checkout's code, so in a worktree the new behaviour has to be run as `PYTHONPATH=src python3 -B -m workstream`.
