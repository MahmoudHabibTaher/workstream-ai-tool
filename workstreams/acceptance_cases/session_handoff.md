# Session handoff

**State:** 5/8 done on `main` at `f7f7f5e`, as of 2026-12-02.

**Just landed:** AC-04 (`85b8f6b177`), AC-05 (`f7f7f5e936`)

**Next:** `ws claim --commit AC-06` (phase 4).

**Gotchas:**
- AC-04: - `src/workstream/review.py` is unchanged: `build_checks` already passes the branch's evidence text to `settle_gates`, so `ws review --checks` shows the new gate.
- The brief's finish order has no `--key` step, but a worker who verifies key by key needs one `ws verify` without `--key` before settling.
- A probe that times out doesn't fail the cases: D-RUN names exit 0 only.
- AC-05: - `assets/PROTOCOL.md` and the ws-coordinate skill don't name `--case` or `--item` yet. They weren't in this task's files.
- `--because` without its flag, and a bare `--commit`, now name `--case` in their refusals, in every project. One existing assertion in `tests/test_tasks.py` was changed to match.
- `make test` took 430.8s here, past the shell's 180s foreground limit, so verify finished in the background.
- Two shell calls weren't single commands: a wait loop on verify's output file, and a `cd` with a pipe for the quoted tests. The brief asks for one command per call.
