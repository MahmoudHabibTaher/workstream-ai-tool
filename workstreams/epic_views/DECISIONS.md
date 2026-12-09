# Decisions: Epics in the views

Settled judgment calls, closed unless new evidence shows up. Append, never rewrite. To reverse an entry, add one that supersedes it.

Entry shape: `## Dnnn (YYYY-MM-DD, <who>): <the call>`, then the reason and the rejected alternative, ending **Closed.** or **Open.**

---

## D001 (2026-12-09, user): scope approved

Surfaces: all four, the Claude Code pane, the web UI (ws serve), VS Code and JetBrains (user, 2026-12-08).
Writes: create an epic or feature, set a stored status (proposed, planned, dropped; done only where ws act allows it), and link or unlink a workstream, each a new guarded ws act action. Marking a feature done stays with ws close. Read-only views and "status and link only" were ruled out (user).
Proof: the owner checks all four surfaces by hand at the end, as jetbrains_ux, vscode_ux and pane_ux did; automated-only and IDE-only checks were ruled out (user).
Linked to the views epic and a new feature, views/epics.

Approved by user on 2026-12-09. **Closed.**
