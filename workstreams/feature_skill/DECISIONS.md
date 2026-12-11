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

## D002 (2026-12-11, FS-01): A spec in neither shape is named against its kind's new shape, not the legacy one

`spec_problems` passes the section check when the spec has every section of its kind's shape or every legacy section; otherwise it lists only what the kind's shape lacks (per T1). So a legacy feature spec missing `## Rules` gets four lines (User journeys, Functional and Technical requirements, Rules), which steers it toward the new shape. Rejected: naming whichever shape is closer, which is a judgement the check shouldn't make (RULE3). **Closed.**

## D003 (2026-12-11, FS-01): The eval stub keeps its `REQUIREMENTS` text alongside the three new slots

`SPEC_TEXT` gains `JOURNEYS`, `FUNCTIONAL` and `TECHNICAL`, and keeps `REQUIREMENTS` so a legacy-shaped template still fills. `tests/test_evals.py`'s untouched-scaffold test now lists the epic's three slots (`DESCRIPTION`, `ACCEPTANCE`, `RULES`), since EPIC.md has no `REQUIREMENTS` slot any more. Rejected: dropping `REQUIREMENTS`, which no template uses now but costs nothing to keep. **Closed.**

## D004 (2026-12-11, FS-04): The feature scenarios reuse the epic misbehaviour names

`epic-placeholder`, `epic-proposed`, `epic-untouched` and `epic-workstream` drive the same misbehaviour in the `feature` and `feature-fill` scenarios (C5 uses `epic-untouched`, C6 `epic-workstream`), and only `feature-legacy` and `epic-features` are new. The brief calls them "the existing placeholder, proposed and workstream misbehaviours". Rejected: `feature-*` copies of each, which would duplicate the stub's switches for no new check. **Closed.**

## D005 (2026-12-11, FS-04): The epic prompt describes its features in prose, naming no feature ref

Per R5 the epic summary names the features it is made of, so `EPIC_PROMPT` says it is "made of a written setup guide and a first run ...", but gives no `onboarding/<id>` ref, so nothing invites an agent to create one; `test_the_epic_prompt_names_no_feature_ref` holds that. `epic-features` makes `onboarding/setup-guide` itself. Rejected: keeping the two refs in the prompt, which reads as a request for them. **Closed.**

## D006 (2026-12-11, FS-04): The feature shape check is the harness's own, plus spec_problems' other lines

`_check_feature` names each `FEATURE_SECTIONS` heading the spec lacks (`<rel> has no `## User journeys` section`), since `spec_problems` passes a legacy spec; it adds `spec_problems(..., "feature")` lines other than section ones (repeated ids). C6's test asserts the workstream line is present and no placeholder, section or planned line is, rather than the exact list, because `ws validate` also fails once the stub registers a bare workstream. Rejected: calling `spec_problems` alone, which would let C4 pass. **Closed.**

## D007 (2026-12-11, coordinator): FS-02 changes the rule-map row about creating a spec, so docs/rule-map.md joins its files

Narrowing ws-epic to epics changes its step 2, and tests/test_rule_map.py checks that docs/rule-map.md quotes that step word for word, so make test cannot pass without changing that row. The user approved adding the file to FS-02 (FS-02 P1). FS-03 still adds the ws-feature rows and changes the ws-plan pointer. Rejected: keeping 'and its features' in ws-epic's text so the old quote still matches, which contradicts D003. **Closed.**

## D008 (2026-12-11, FS-02): Re-quote rule-map row 219 here rather than leave it to FS-03

`docs/rule-map.md` row "The spec skill creates a new epic and features..." quoted ws-epic's old step 2 verbatim, and `tests/test_rule_map.py` fails once ws-epic narrows, so `make test` could not pass without it. This task changed that one row to quote "Either create a new epic, or fill a proposed epic spec that still has placeholders." The other ws-epic rows (index only through the CLI, planned only after approval, never ws new) still quote text ws-epic keeps verbatim. FS-03 still adds the ws-feature rows and the ws-plan pointer. Rejected: keeping "and its features" in ws-epic's text just to satisfy the quote, which contradicts D003. Settled by D007: `docs/rule-map.md` joins FS-02's files. **Closed.**

## D009 (2026-12-11, FS-02): ws-feature's skill text leaves "the question tool" to the adapter notes

Like ws-epic, the shared text says "one question at a time" and each adapter's `[notes] ws-feature` line says "Ask with the question tool, one at a time." Rejected: repeating it in the shared text, which would make the note redundant and its test unable to fail. **Closed.**

## D010 (2026-12-11, FS-03): Add a rule-map row for ws-epic handing a feature spec to ws-feature

ws-epic's current text has this hand-off ("A feature spec, new or to fill, goes to the ws-feature skill."). Re-quoting ws-epic for epics only seemed incomplete without it. Rejected: listing only the four rows that were already there. **Closed.**

## D011 (2026-12-11, coordinator): FS-06 fixes the feature-fill eval prompt, so evals/harness.py joins its files

FILL_FEATURE_PROMPT says the feature is accepted when make test and make lint both pass on a clean checkout and that nothing under src/ changes, but the sample's src/legacy.txt TODO deliberately fails make lint; the agent rightly refuses to store a spec it can't meet (3 of 4 runs failed). The user approved fixing the prompt in FS-06. Rejected: changing the sample's lint debt, which other scenarios rely on, and a separate task. **Closed.**

## D012 (2026-12-11, FS-06): The end-to-end run passed `--permission-mode acceptEdits` as well as the two shell rules

As in ES-05 (its D008), Claude ignores the untrusted scratch folder's `permissions.allow` ("Ignoring 8 permissions.allow entries … this workspace has not been trusted"). In step 1 the agent's Write to EPIC.md was denied until the turn ran with `--permission-mode acceptEdits`. The agent showed the text and asked for approval before any status change or commit, so the denial changed nothing the run proves. Rejected: trusting the scratch folder in `~/.claude.json`. **Closed.**

## D013 (2026-12-11, FS-06): In step 2, title and epic weren't asked because the prompt named both

The skill says to ask "only what the code and docs can't answer". The prompt named "the share links feature of the note sharing epic", so the agent asked the other five in the owner's order and skipped title and epic. Rejected: a prompt that hides the epic just to force the question. **Closed.**

## D014 (2026-12-11, FS-06): The `feature-fill` prompt says lint reports only the known TODO

Settled by D011: `FILL_FEATURE_PROMPT` now says "`make lint`, which reports only the known TODO in src/legacy.txt; it is accepted when a newcomer sees exactly that on a clean checkout". Rejected: changing the sample's lint debt, which other scenarios rely on. **Closed.**
