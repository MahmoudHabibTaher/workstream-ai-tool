# Session handoff

**State:** 8/10 done on `main` at `886944e`, as of 2026-12-09.

**Just landed:** EV-07 (`886944e504`)

**Next:** `ws claim --commit EV-05` (phase 2).

**Gotchas:**
- EV-07: - `ui/vscode/package-lock.json` still says `0.2.0` at its top level; the earlier 0.2.0 bump changed both files. It isn't in this task's files, and `npm ci` doesn't check the root version.
- `ws act epic-new`'s placeholder warning didn't show in the extension's message (the run showed only `committed 1241640: epic views/new: epic-new (ws act)`), so it seems to go to stderr, which a successful act doesn't show. Not changed here.
