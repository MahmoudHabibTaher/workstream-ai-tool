# Session handoff

**State:** 1/8 done on `main` at `18d78f9`, as of 2026-12-02.

**Just landed:** AC-01 (`18d78f9ab2`)

**Next:** `ws claim --commit AC-02 AC-03` (phase 2).

**Gotchas:**
- AC-01: - `tasks.cases(task)` gives `(item number, id, text)` in order. `tasks.item_cases(item)` gives `(id, text)` for one item. Both leave out malformed cases, so they are safe on an unvalidated queue.
- `ws show` and the brief share `tasks.acceptance_lines(task)`.
- `ws update --acceptance` keeps an item's cases (it only replaces `text` and drops `expect`). No test pins this.
- An unknown key inside `[cases]` is ignored, as in every section but `[baseline]`, so a misspelt `kinds` reads as no kinds.
- `ws validate` over this repo gave the same last lines from the installed `ws` and from this branch: `OK: 20 workstream(s), no integrity problems (2 warning(s))`.
