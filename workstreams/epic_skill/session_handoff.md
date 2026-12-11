# Session handoff

**State:** 5/5 done on `main` at `15b3f82`, as of 2026-12-11.

**Just landed:** ES-05 (`15b3f82af1`)

**Next:** The queue is finished; `ws close` closes the workstream.

**Gotchas:**
- ES-05: - `agents` and `views` are already done with placeholder sections, and `ws validate` does not flag them today. Filling them, below, removes that gap.
- Always-on is at 174 of 175 on both agents (recorded in 0027 under Left open).

### Proposed spec text

Replace everything from `## Description` to the end of each file with the block given for it. The coordinator applies these on `main` at close, on the owner's yes, then runs `ws close --done core/spec-writing`.

**epics/core/EPIC.md**

```markdown
