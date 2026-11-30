# Session handoff

**State:** 6/7 done on `main` at `bd5ce31`, as of 2026-11-30.

**Just landed:** PQ-06 (`bd5ce3123a`)

**Next:** `ws claim --commit PQ-07` (phase 3).

**Gotchas:**
- PQ-06: - A real Claude run under `acceptEdits` may not be allowed to write a draft plan outside the repo, and one left in the repo root fails D016's check. Worth watching on the first real `plan` run (R4).
- `python3 -m unittest tests.test_evals` needs `PYTHONPATH=src:.` outside `make`.
