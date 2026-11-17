# Session handoff

**State:** 2/7 done on `main` at `b3469d8`, as of 2026-11-17.

**Just landed:** PQ-02 (`b3469d8481`)

**Next:** `ws claim --commit PQ-03` (phase 1).

**Gotchas:**
- PQ-02: - The ws-plan skill (`src/workstream/assets/skills/ws-plan/SKILL.md:23` and its copy `.claude/skills/ws-plan/SKILL.md:23`) still shows `ws seed -w <id> --from-plan <plan file>` with no `--approved-by`; a planner following it now gets the refusal. That text belongs to PQ-05. README's example was updated here, since it would otherwise show a command that is refused.
- `ws seed --from-plan --force` (reseeding) replaces the `plan` record with the new approver, date and hash.
