# Session handoff

**State:** 6/9 done on `main` at `c204992`, as of 2026-12-10.

**Just landed:** EF-06 (`c2049925a5`)

**Still in progress:** EF-07 (coordinator)

**Next:** `ws claim --commit EF-04` (phase 2).

**Gotchas:**
- EF-06: - The extension's version assertion in `tests/test_vscode_files.py` (the last line of `test_the_epic_writes_show_only_where_offered`) moved from 0.3.0 to 0.3.1 along with the bump.
- `ui/vscode/README.md` gained two bullets (the id box, and the warnings). That file isn't in the expected list, but the brief points at it.
- C2 has a logic test only. Removing `idRule` from a live store's snapshot in the integration run would race the watcher's reload.
