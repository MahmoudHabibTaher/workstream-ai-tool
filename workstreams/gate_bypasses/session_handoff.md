# Session handoff

**State:** 2/7 done on `main` at `4ca3929`, as of 2026-12-04.

**Just landed:** GB-01 (`8ffbe4d594`), GB-02 (`4ca3929617`)

**Open decisions:**
- D004: C1 is proven with main moved on before the hand merge, because T4 accepts a record of the landed tree (waiting: GB-04, GB-05, GB-07)

**Next:** `ws claim --commit GB-03 GB-06` (phase 2).

**Gotchas:**
- GB-01: - agent_adapters D007 ("`ws update --status done` refuses a commit that hasn't landed") and `docs/decisions/0008-agent-adapters.md:40` ("`ws update` now refuses a commit that isn't on the integration branch") describe the ancestry check that D-STATUS removed. The docs line is now stale. I left it alone: it's a decision record, and writing it up belongs to the docs work.
- GB-02: - `ws settle` deletes the task's run records once it lands (`settle.py` `shutil.rmtree(verify.runs_dir(...))`), so "a post-merge record" in C3 is checked through the settled `verification`: its tree is the merge's tree, not the branch's, and its result passes.
- The fast-forward limit should be added to the decision record for D-LANDED when it is written up, as T5 asks.
