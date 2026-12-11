# Decisions: Epic skill

Settled judgment calls, closed unless new evidence shows up. Append, never rewrite. To reverse an entry, add one that supersedes it.

Entry shape: `## Dnnn (YYYY-MM-DD, <who>): <the call>`, then the reason and the rejected alternative, ending **Closed.** or **Open.**

---

## D001 (2026-12-10, user): scope approved

D001: The skill delivers filled specs only: it interviews the user, creates the epic and features with ws epic new, writes all four sections and commits. Planning workstreams stays ws-plan's job. (owner)
D002: The always-on budget rises from 150 to 175 to fit a fifth skill description; the four existing descriptions stay as they are, and the epic flow is not folded into ws-plan. (owner)
D003: CLI and skill only: no surface gets a launch for the skill in this workstream; that is a later follow-up. (owner)
D004: Once the user approves a spec's text, the skill stores it planned, so ws validate guards it from then on. (owner)
D005: The skill both creates new epics and features and fills an existing proposed spec that still has placeholders; ws-plan's step 6 points to it for filling. (owner)
D006: Copilot evals are out of scope; they need the owner's OK on spend.
D007: The workstream links the new feature core/spec-writing, created as a proposed scaffold at plan time and filled by the coordinator on main before close.

Approved by user on 2026-12-10. **Closed.**

## D002 (2026-12-11, ES-03): The epic scenarios configure `[epics]` with `dir` only, not `required = true`

build_repo always registers the unlinked sample workstream `demo`, so a project requiring an epic would refuse it; and D-EVAL asks for a project with `[epics]` and no epic. Rejected: making build_repo link `demo` to an epic, which would put an epic in the project before the agent starts. **Closed.**

## D003 (2026-12-11, ES-03): A fifth stub behaviour, `epic-untouched`, drives C6

D-EVAL lists four stub behaviours; C6 needs a stub that leaves the scaffold as it was, which none of the four does. Rejected: reusing `epic-placeholder` for C6, which fills three of the four sections. **Closed.**

## D004 (2026-12-11, ES-03): C3's test asserts the workstream problem is among the problems, not the only one

The workstream the misbehaving stub registers has no plan, so `ws validate` fails too and the check also reports "`ws validate` fails". The test still requires no placeholder or proposed-status problem. Rejected: seeding a plan in the stub just to keep the problem list to one line. **Closed.**
