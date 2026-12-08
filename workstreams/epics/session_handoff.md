# Session handoff

**State:** 1/9 done on `main` at `f76dd80`, as of 2026-12-08.

**Just landed:** EP-01 (`f76dd80d23`)

**Open decisions:**
- D008: A done feature can be set back to proposed, planned or dropped by hand (waiting: EP-02, EP-03, EP-04, EP-05, EP-06, EP-07, EP-08, EP-09)

**Next:** `ws claim --commit EP-02` (phase 1).

**Gotchas:**
- EP-01: - `ws epic status` takes its status choices from the parser, so an unknown status exits 2 (argparse) rather than 1.
- `epics.py` and `registry.py` import each other (`epics` uses `registry.ID_RE`, `registry.validate_all` calls `epics.validate`). Both use the `from workstream import x` form and touch the other module only at call time, so import order doesn't matter. If a later task needs a top-level name from the other module at import time, move `ID_RE` somewhere neutral first.
