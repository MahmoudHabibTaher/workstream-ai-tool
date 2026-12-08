# Session handoff

**State:** 4/9 done on `main` at `c870f0d`, as of 2026-12-08.

**Just landed:** EP-03 (`c870f0db6d`)

**Open decisions:**
- D017: The hook denies every file under the epics folder, on any branch (waiting: EP-05, EP-07, EP-09)
- D022: A link added after close doesn't change the close record (D014's question) (waiting: EP-05, EP-06, EP-07, EP-09)

**Next:** `ws claim --commit EP-05 EP-06` (phase 3).

**Gotchas:**
- EP-03: - `epics.derived` isn't called by the snapshot yet: `snapshot.py` is EP-05's file (D-SNAP).
- `ws close --done` marks a feature done even when its spec still has template placeholders, after which `ws validate` fails until the spec is filled. Close doesn't check spec text; a guard for that, if wanted, is a separate call.
