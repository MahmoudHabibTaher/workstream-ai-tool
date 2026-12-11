# Session handoff

**State:** 2/6 done on `main` at `624c8aa`, as of 2026-12-11.

**Blocked:**
- FS-02: the work is done and `ws verify` passed, but `ws evidence check` fails "the diff stays within the task's files: docs/rule-map.md". Narrowing ws-epic breaks a verbatim quote `tests/test_rule_map.py` checks, so `make test` needs the one-row rule-map change in P1. The coordinator can add `docs/rule-map.md` to FS-02's files with `ws update FS-02 --files docs/rule-map.md`, or settle P1 otherwise.; evidence on task/fs-02

**Next:** Nothing is ready: see the blocked tasks below, or anything still in progress.

**Gotchas:**
- FS-02: - ws-plan step 6 still says "A spec to write or fill goes to the ws-epic skill." and README still says five skills: FS-03's job.
