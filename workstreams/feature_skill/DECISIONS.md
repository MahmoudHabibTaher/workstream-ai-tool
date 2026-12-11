# Decisions: Feature skill

Settled judgment calls, closed unless new evidence shows up. Append, never rewrite. To reverse an entry, add one that supersedes it.

Entry shape: `## Dnnn (YYYY-MM-DD, <who>): <the call>`, then the reason and the rejected alternative, ending **Closed.** or **Open.**

---

## D001 (2026-12-11, user): scope approved

D001: Feature specs get a new template: Description, User journeys (### J1, J1 the happy path), Acceptance criteria, Functional requirements (### R1), Technical requirements (### TR1), Rules. Specs in the old four-section shape keep validating; nothing is migrated. (owner)
D002: Epic specs get Description, Acceptance criteria and Rules. Requirements and journeys are left to the features, where an epic's would mostly repeat them; Rules stay because every linked brief carries them. Accepted cost: an epic with no features is a thin spec on its own. (owner)
D003: ws-epic writes and fills epics only and points features to a new ws-feature skill; the epic eval drops its features and new feature evals cover them. (owner)
D004: The always-on budget rises past 200, to 250: context is worth more than the tokens. (owner)
D005: ws-feature interviews in the owner's order: summary, user journeys (at least a happy one), acceptance criteria, functional requirements, technical requirements, title and epic. ws-epic: summary (with its features), acceptance criteria, title. Rules are proposed from the answers, not asked.
D006: On an unknown epic, ws-feature scaffolds it proposed with ws epic new and leaves it for ws-epic, rather than stopping after the interview.
D007: The workstream links a new feature core/feature-specs, created as a proposed scaffold at plan time and filled by the coordinator on main before close.
D008: Copilot evals are out of scope; they need the owner's OK on spend.

Approved by user on 2026-12-11. **Closed.**
