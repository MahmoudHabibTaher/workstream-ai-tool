# Session handoff

**State:** 7/10 done on `main` at `b8fd632`, as of 2026-12-16.

**Just landed:** RL-07 (`b8fd63202e`)

**Next:** `ws claim --commit RL-08` (phase 3).

**Gotchas:**
- RL-07: - Always-on is now 240 of 250 on both agents (it was 194 when T14 was written). ws-retro's description took about 19 of that. There are only 10 tokens left for any later skill.
- This repo's installed copies (`.claude/skills/`, `.github/skills/`) don't have ws-retro or the new closing yet. R9 needs them installed, but `.claude/` can't be edited from a worker and isn't in this task's files.
- The coordinator's `ws close` step still says "Close without asking only if the user asked for the run to finish". The whole review and the retro both need the owner's answers, so an autopilot run can't finish them unattended. Whether autopilot skips them or stops there is not settled.
