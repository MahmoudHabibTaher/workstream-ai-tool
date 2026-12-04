# Decisions: Gate bypasses

Settled judgment calls, closed unless new evidence shows up. Append, never rewrite. To reverse an entry, add one that supersedes it.

Entry shape: `## Dnnn (YYYY-MM-DD, <who>): <the call>`, then the reason and the rejected alternative, ending **Closed.** or **Open.**

---

## D001 (2026-12-04, user): scope approved

Scope from reports/Workstream versus GSD Core.md, Priorities: fix ws's own bypasses before borrowing from GSD Core.
ws update: refuse --status done (use ws settle --commit) and --status in-progress (use ws claim); todo, blocked and deferred stay. Running the gates inside ws update was rejected: two landing paths.
ws add and ws seed <json>: the same task checks as plan seeding, new tasks must be todo, and on an approved standard or full queue --because Dnnn naming the decision, recorded first.
[gates]: scope and missing verify default to warn for every project; this repo blocks both.
Proof: a scripted no-model run of each bypass, plus make eval AGENT=claude-code on Opus 5.5 at medium effort with a new done scenario.

Approved by habib on 2026-12-04. **Closed.**
