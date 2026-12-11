# Progress: Feature skill

Append-only log, newest entry on top: the date, the task, what changed, and a link to its evidence file.

Created 2026-12-11 from `main` at `db7d96c`.

---

## 2026-12-11: FS-06: End-to-end proof, evals and record 0028

Merged as `b8db166a28`. Verified: test pass, audit pass. [Evidence](evidence/FS-06.md).

## 2026-12-11: FS-05: Install both skills in this repo

Merged as `6056256df8`. Verified: test pass, audit pass. [Evidence](evidence/FS-05.md).

## 2026-12-11: FS-03: ws-plan pointer, rule map and README

Merged as `99c887a90d`. Verified: test pass, audit pass. [Evidence](evidence/FS-03.md).

## 2026-12-11: FS-02: The ws-feature skill, ws-epic narrowed, budget and roles

Merged as `85c4986914`. Verified: test pass, audit pass. [Evidence](evidence/FS-02.md).

## 2026-12-11: FS-02 blocked

the work is done and `ws verify` passed, but `ws evidence check` fails "the diff stays within the task's files: docs/rule-map.md". Narrowing ws-epic breaks a verbatim quote `tests/test_rule_map.py` checks, so `make test` needs the one-row rule-map change in P1. The coordinator can add `docs/rule-map.md` to FS-02's files with `ws update FS-02 --files docs/rule-map.md`, or settle P1 otherwise.. Evidence on `task/fs-02`.

## 2026-12-11: FS-04: Spec eval scenarios

Merged as `c11ac5ecff`. Verified: test pass. [Evidence](evidence/FS-04.md).

## 2026-12-11: FS-01: Epic and feature spec shapes

Merged as `d0570812bf`. Verified: test pass. [Evidence](evidence/FS-01.md).
