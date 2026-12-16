# Session handoff

**State:** 10/10 done on `main` at `5c7a2e0`, as of 2026-12-16.

**Just landed:** RL-10 (`5c7a2e0a34`)

**Text to apply:**
- RL-10: epics/core/review-loop.md (evidence/RL-10.md)

**Next:** The queue is finished; `ws close` closes the workstream.

**Gotchas:**
- RL-10: - The end-to-end retro check needed a real `ws settle` refusal, not `--dry-run`, because a dry run records none (D-RETRO-CLI as settled by RL-04).
- `ws new` on a second workstream leaves the registry uncommitted, so a following `ws claim` refuses with "dirty tracking path" until it is committed.
