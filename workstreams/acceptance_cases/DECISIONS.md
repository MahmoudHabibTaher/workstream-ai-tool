# Decisions: Acceptance cases

Settled judgment calls, closed unless new evidence shows up. Append, never rewrite. To reverse an entry, add one that supersedes it.

Entry shape: `## Dnnn (YYYY-MM-DD, <who>): <the call>`, then the reason and the rejected alternative, ending **Closed.** or **Open.**

---

## D001 (2026-12-02, user): scope approved

The user chose test cases decided at planning and linked to tests, over matching quotes to verify logs.
Cases are required by task kind, from the project's config, on standard and full tiers; other items stay as they are.
ws verify runs each linked test and judges it by exit 0 alone, never by its output. A test runner that exits 0 when there are no tests counts as a failure; the probe with a test name that can't exist is how that is checked.
Red-before-green is left out of this workstream.
The user asked for public tools to be considered; none is adopted (see Context).
Planner's calls, approved with the plan: no Gherkin or new dependency, links live in the evidence file, one case command per project, and manual confirmation stays out.

Approved by habib on 2026-12-02. **Closed.**
