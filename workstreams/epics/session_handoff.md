# Session handoff

**State:** 10/11 done on `main` at `e65dd7d`, as of 2026-12-08.

**Just landed:** EP-07 (`e65dd7d009`)

**Open decisions:**
- D042: Acceptance 3's Copilot half is not met; the Copilot adapter stays uninstalled (waiting: EP-09)

**Text to apply:**
- EP-07: .workstream/adapters.json (evidence/EP-07.md)

**Next:** `ws claim --commit EP-09` (phase 5).

**Gotchas:**
- EP-07: - `ws adapt` run through the `ws` on PATH uses main's installed assets, so it rewrote nothing; the branch's copies come from `PYTHONPATH=src python3 -B -m workstream adapt claude-code`.
- Regenerating the copies changes their hashes in `.workstream/adapters.json`, which isn't in this task's files and `[gates] scope = "block"`. Without the new hashes the next `ws adapt` refuses `.claude/skills/ws-plan/SKILL.md` as "edited by hand". The file is under Text to apply.
