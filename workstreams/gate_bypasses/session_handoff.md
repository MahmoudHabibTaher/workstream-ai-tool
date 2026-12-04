# Session handoff

**State:** 4/7 done on `main` at `9096af5`, as of 2026-12-04.

**Just landed:** GB-03 (`21fca4d7ef`), GB-06 (`9096af5ba1`)

**Open decisions:**
- D004: C1 is proven with main moved on before the hand merge, because T4 accepts a record of the landed tree (waiting: GB-04, GB-05, GB-07)

**Next:** `ws claim --commit GB-04` (phase 3).

**Gotchas:**
- GB-03: - `ws seed <json>` now refuses a task whose `verify` names a key not in `[commands]`, which it used to accept. Any skill or doc that seeds before setting `[commands]` would now fail. I did not check the skills for this.
- `src/workstream/assets/skills/ws-coordinate/SKILL.md` (outside the expected files) said "`ws add`, then `ws decide`", which now fails on an approved queue. I reversed it to decide first, then `ws add --because <Dnnn>`. `PROTOCOL.md` and the docs don't yet mention `--because` or todo-only seeds; that belongs to the docs work.
- GB-06: - `python3 -m unittest tests.test_evals` needs `PYTHONPATH=src` outside `make test`.
