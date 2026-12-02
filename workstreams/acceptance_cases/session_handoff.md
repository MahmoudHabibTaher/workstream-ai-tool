# Session handoff

**State:** 6/8 done on `main` at `04df829`, as of 2026-12-02.

**Just landed:** AC-06 (`04df829e0f`)

**Next:** `ws claim --commit AC-07` (phase 5).

**Gotchas:**
- AC-06: - `ws adapt` was first run in the integration checkout by mistake. It changed only `toolVersion` there, 0.1.0 to 0.2.0, in `.workstream/adapters.json`. That edit was left uncommitted. This branch makes the same change.
- The new worker rule is in every brief, with or without cases, and adds 81 tokens to it.
- The brief asks for one shell command per call. Some early reads here chained several.
