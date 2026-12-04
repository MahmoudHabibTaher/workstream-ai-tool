# Session handoff

**State:** 5/7 done on `main` at `e37eac3`, as of 2026-12-04.

**Just landed:** GB-04 (`e37eac3188`)

**Next:** `ws claim --commit GB-05` (phase 4).

**Gotchas:**
- GB-04: - The installed `ws` is an editable install of the main checkout's `src`, which doesn't know `[gates]`. This branch's `.workstream/config.toml` sets it, so every `ws` command run against this worktree with the installed code fails with `unknown key(s): gates`. I ran `ws evidence new`, `ws verify`, `ws commit` and `ws evidence check` with `PYTHONPATH=<worktree>/src` so the branch's own code reads its config. Once this lands on main the main checkout's code reads it too; until then, any other worktree that merges main before GB-04 lands is unaffected, but anything reading this branch's config with older code fails.
- `docs/` and `PROTOCOL.md` don't describe `[gates]` yet; that belongs to the docs work (GB-07 names the decision record).
