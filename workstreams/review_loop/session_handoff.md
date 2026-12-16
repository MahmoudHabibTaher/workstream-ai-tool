# Session handoff

**State:** 11/14 done on `main` at `14cb877`, as of 2026-12-16.

**Just landed:** RL-12 (`14cb8774cf`)

**Still in progress:** RL-11 (coordinator), RL-13 (coordinator)

**Text to apply:**
- RL-10: epics/core/review-loop.md (evidence/RL-10.md)

**Next:** `ws claim --commit RL-14` (phase 4).

**Gotchas:**
- RL-12: - test_settle imports `load_schema` and `problems` from test_schema, so test_schema can't import SettleTestCase (a circular import); the sample workstream's few worker steps are written out in JsonOutputsValidateTests.
- `audit context` and `audit usage` print different row shapes under one --json; audit.schema.json takes either per item (oneOf).
