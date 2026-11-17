# Session handoff

**State:** 1/7 done on `main` at `195d36a`, as of 2026-11-17.

**Just landed:** PQ-01 (`195d36a14d`)

**Next:** `ws claim --commit PQ-02` (phase 1).

**Gotchas:**
- PQ-01: - Fixture plans gained an `R` section and citations only. `--approved-by` belongs to PQ-02 (it adds that refusal, per PLAN.md T2 and the task table), so PQ-02 adds it to the same fixtures.
- The eval sample `PLAN` in `evals/harness.py` now has `## 2. Requirements` with R1, so its later sections renumber (3 Traps, 4 Design, 5 Tasks, 6 End-to-end); every `_task` cites `R1`, `T1` and `D-FILES`, so the sample seeds with no coverage warnings.
