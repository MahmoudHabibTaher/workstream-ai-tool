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
