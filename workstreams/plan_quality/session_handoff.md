# Session handoff

**State:** 5/7 done on `main` at `6110567`, as of 2026-11-30.

**Just landed:** PQ-05 (`6110567dd9`)

**Next:** `ws claim --commit PQ-06` (phase 2).

**Gotchas:**
- PQ-05: - The `ws` on PATH reads the main checkout's assets, so `ws adapt claude-code` run in a worktree wrote nothing; `PYTHONPATH=src python3 -B -m workstream adapt claude-code` regenerated from the worktree's source.
- `test_every_command_they_mention_parses` parses any backticked `ws ...` in the protocol, so a partial command like `ws decide --closes` fails it.
