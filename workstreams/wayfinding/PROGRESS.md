# Progress: Wayfinding

Append-only log, newest entry on top: the date, the task, what changed, and a link to its evidence file.

Created 2026-12-16 from `main` at `244bb22`.

---

## 2026-12-16: WF-08: End-to-end proof, evals and decision record

Merged as `202b30f0d6`. Verified: test pass, audit pass. [Evidence](evidence/WF-08.md).

## 2026-12-16: WF-07: Install in this repo

Merged as `77284339d8`. Verified: test pass, audit pass. [Evidence](evidence/WF-07.md).

## 2026-12-16: WF-05: ws-run and ws-plan point to ws-wayfind; rule map and README

Merged as `6815a5ca00`. Verified: test pass, audit pass. [Evidence](evidence/WF-05.md).

## 2026-12-16: WF-04: The ws-wayfind skill, map-shape protocol and wayfinder role

Merged as `d77a6e6574`. Verified: test pass, audit pass. [Evidence](evidence/WF-04.md).

## 2026-12-16: WF-06: The wayfind eval scenario

Merged as `6296fa73fa`. Verified: test pass. [Evidence](evidence/WF-06.md).

## 2026-12-16: WF-02: A ticket lands only on a decision

Merged as `cbfb082879`. Verified: test pass. [Evidence](evidence/WF-02.md).

## 2026-12-16: WF-01: The decide tier: scaffold, validate and seed a map

Merged as `840cb21d92`. Verified: test pass. [Evidence](evidence/WF-01.md).

## 2026-12-16: WF-01 blocked

the work is done and verified, but `make test` needs `decide` in the tier enums of schema/tasks.schema.json and schema/registry.schema.json, which are outside the task's files, so the scope gate fails; the coordinator must add both paths to WF-01's files, see P4. Evidence on `task/wf-01`.

## 2026-12-16: WF-03: Grilling rounds in ws-epic, ws-feature and ws-plan

Merged as `49a37c5d6e`. Verified: test pass, audit pass. [Evidence](evidence/WF-03.md).
