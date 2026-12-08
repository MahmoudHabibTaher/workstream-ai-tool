# Session handoff

**State:** 8/11 done on `main` at `66ad8bd`, as of 2026-12-08.

**Just landed:** EP-06 (`66f76f3657`), EP-08 (`66ad8bd896`)

**Next:** `ws claim --commit EP-07 EP-11` (phase 4).

**Gotchas:**
- EP-06: - `plan.spec_ref_warnings` imports `epics` inside the function because `epics` imports `plan` at module level.
- EP-08: - The real Claude Code run of plan-epic (`make eval AGENT=claude-code SCENARIOS=plan-epic`) is the last task's job (T10), and isn't run here.
- The good stub follows `ws new`'s refusal to `ws epic list` and takes the first id; it doesn't read the ws-plan skill, so a pass with the stub says nothing about whether the skill tells a real planner to link.
