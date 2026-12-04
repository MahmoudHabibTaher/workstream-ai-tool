# Session handoff

**State:** 6/7 done on `main` at `0541ffb`, as of 2026-12-04.

**Just landed:** GB-05 (`0541ffb916`)

**Next:** `ws claim --commit GB-07` (phase 5).

**Gotchas:**
- GB-05: - The installed `ws` is an editable install of the main checkout, so `ws adapt claude-code --check` run by `ws verify` compared the generated copies with main's skill assets and failed with "stale". The first verify run recorded that failure. The rerun with `PYTHONPATH=<worktree>/src`, so the branch's own code reads its own assets, passed. Once this lands, main's assets match. GB-04 hit the same thing with `[gates]`.
- `.github` holds only CI workflows here; no Copilot copies exist to refresh.
- Left for GB-07, as earlier tasks noted: agent_adapters D007 and `docs/decisions/0008-agent-adapters.md:40` still describe the removed ancestry check, and the D-LANDED record should state the fast-forward limit (D005).
- The rule map's kotlin row "Touching files a task didn't name warns, without blocking" stays as the default; the new row beside it says `[gates]` can make it block.
