# Session handoff

**State:** 3/7 done on `main` at `69b34f1`, as of 2026-11-17.

**Just landed:** PQ-03 (`69b34f1402`)

**Next:** `ws claim --commit PQ-04` (phase 1).

**Gotchas:**
- PQ-03: - `parse_plan` now returns a fifth element, the questions; its only callers were seed and three tests, which were updated.
- The ws-plan skill text doesn't yet describe `ws-open` or `awaits`; that belongs to PQ-05.
- Seed writes the new `awaits` field into every task it saves (normalize_task defaults), so any queue rewritten by the CLI will gain `"awaits": []`.
