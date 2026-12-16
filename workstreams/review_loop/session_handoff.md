# Session handoff

**State:** 12/14 done on `main` at `9ba584f`, as of 2026-12-16.

**Just landed:** RL-13 (`9ba584f110`)

**Still in progress:** RL-11 (coordinator), RL-14 (coordinator)

**Text to apply:**
- RL-10: epics/core/review-loop.md (evidence/RL-10.md)

**Next:** Nothing is ready: see the blocked tasks below, or anything still in progress.

**Gotchas:**
- RL-13: - `src/workstream/launch.py` (the launch-time "dirty" check, around line 86) still says only "uncommitted tracking paths (an orchestrator may be mid-step): ..." without the fix. It is outside this task's expected files, so it was left alone; it could reuse `act.dirty_refusal`'s wording.
- `src/workstream/settle.py` `check_checkout` refuses with "uncommitted changes:" and no fix either; same note.
