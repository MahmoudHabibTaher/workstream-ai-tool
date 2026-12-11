# Session handoff

**State:** 6/6 done on `main` at `b8db166`, as of 2026-12-11.

**Just landed:** FS-06 (`b8db166a28`)

**Next:** The queue is finished; `ws close` closes the workstream.

**Gotchas:**
- FS-06: - `docs/decisions/0027-epic-skill.md:10` still says the `epic` eval asks for "an epic with two features" (from FS-04). It's outside FS-06's files, so 0028 says that the eval changed instead.

### Proposed spec text

Replace everything from `## Description` to the end of `epics/core/feature-specs.md` with the block below. The header lines above `## Description` stay as they are. The coordinator applies this on `main` at close, on the owner's yes, then runs `ws close --done core/feature-specs`.

```markdown
