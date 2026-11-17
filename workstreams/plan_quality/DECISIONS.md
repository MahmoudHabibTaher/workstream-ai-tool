# Decisions: Plan quality

Settled judgment calls, closed unless new evidence shows up. Append, never rewrite. To reverse an entry, add one that supersedes it.

Entry shape: `## Dnnn (YYYY-MM-DD, <who>): <the call>`, then the reason and the rejected alternative, ending **Closed.** or **Open.**

---

## D001 (2026-11-17, user): scope approved

The user chose to focus on planning quality, through mechanical plan checks only (gaps 2, 3, 6 and 9 of docs/spec-driven-gaps.md); a plan-review step, planner guidance beyond describing the checks, and plan amendment were not chosen. Strictness: seed refuses what is new (no or uncited requirement, unawaited question, missing approver), uncited traps and designs only warn, and validate stays quiet on closed workstreams. Proof: a new planning eval scenario, plus the existing Claude Code evals; Copilot evals stay out. Earlier standing choices hold: no automatic comparison of results against worded acceptance (mbz_feedback D001), Opus 5.5 at medium effort for workers and evals. **Closed.**

## D002 (2026-11-17, PQ-01): on lite, an uncited requirement warns instead of being ignored

A lite plan may leave requirements out, but if it states one no task cites, seed warns (`no task cites requirement R1 in its findings`) rather than refusing or staying silent. Rejected: refusing on lite, which contradicts "Lite may leave requirements out" in spirit; ignoring it, which hides a real gap. **Closed.**

## D003 (2026-11-17, PQ-01): a finding counts as citing an id by its text before any colon

`coverage_problems` reads `"R1"` and `"R1: it works"` in `findings` both as citing R1. Rejected: exact string match only, which would refuse a plan whose tasks cite by full heading. **Closed.**

## D004 (2026-11-17, PQ-02): the approval line is its own paragraph at the end of D001's body, before the closed mark

The DECISIONS.md template puts ` **Closed.**` right after the scope-decisions slot, so the slot is filled with the user's decisions (or the no-decisions sentence), a blank line, then `Approved by WHO on DATE.`; the entry reads `... Approved by Ann on 2026-11-17. **Closed.**`. Rejected: a line after `**Closed.**`, which would make the closed mark no longer the entry's end. **Closed.**

## D005 (2026-11-17, PQ-02): on lite, the approval line goes in D001 only when D001 is written

Acceptance 2 says "D001's approval line ... on lite". A lite plan with no ws-decisions block still gets no DECISIONS.md (T7: it is created only through `decisions.append`), so its approval lives only in the queue's `plan` record, which lite always gets. When a lite plan has ws-decisions, D001 is written with the approval line at the end, which is what the lite test shows. Rejected: creating DECISIONS.md on lite just for the approval line, which T7 and D-APPROVE ("the approval record lives in the queue, so lite gets it too") don't ask for. PQ-03's open-questions change creates it the same way, so the line will follow there. **Closed.**

## D006 (2026-11-17, PQ-02): the hash check needs both a PLAN.md on disk and a `plan` record with a string sha256

`plan.approval_warning` returns nothing for a queue whose `plan` is missing or has no string `sha256`, and registry only calls it when PLAN.md exists (a missing PLAN.md is already a required-file problem). The hash is SHA-256 of the UTF-8 PLAN.md text written by seed. Rejected: warning on a malformed record, which is a schema question, not an edit to the plan. **Closed.**
