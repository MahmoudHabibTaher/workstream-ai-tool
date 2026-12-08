# Decisions: Epics and features

Settled judgment calls, closed unless new evidence shows up. Append, never rewrite. To reverse an entry, add one that supersedes it.

Entry shape: `## Dnnn (YYYY-MM-DD, <who>): <the call>`, then the reason and the rejected alternative, ending **Closed.** or **Open.**

---

## D001 (2026-12-08, user): scope approved

Hierarchy: Epic -> Feature only. A workstream's own tasks are the task level; no third spec level, so "task" keeps one meaning.
Storage: one Markdown spec per epic and feature (fixed sections, ### R1 / ### AC1 / ### RULE1) plus a JSON index ws writes (epics/epics.json). SQLite and JSON-only were ruled out.
Linkage: by reference on the registry row; folders stay where they are. A project turns the rule on with [epics] required = true; projects without it behave as today. This repo's 21 workstreams are backfilled into epics, not grandfathered.
Status: stored (proposed, planned, done, dropped) plus derived (active while a linked workstream is open; epic from its features). Only ws close marks a feature done.
UI scope: CLI and snapshot only. Pane, web, VS Code and JetBrains views are a follow-up workstream.
On close: ws close records which linked features a workstream finished, and refuses until each linked feature is named done or left open.

Approved by habib on 2026-12-08. **Closed.**
