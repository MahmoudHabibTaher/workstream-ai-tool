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

## D007 (2026-11-17, PQ-03): a lite plan with questions but no ws-decisions gets a D001 too

So that questions always number from D002, as D-OPEN says ("numbered after D001"), seed writes D001 with the no-scope-decisions sentence and the approval line before the open decisions when a lite plan has questions and no `ws-decisions` block. This also follows D005's note that the approval line follows when PQ-03 creates the file. Rejected: numbering the first question D001 on lite, which would make the D ids depend on the tier. **Closed.**

## D008 (2026-11-17, PQ-03): ws validate passes the log's ids to validate_tasks from registry.py

`validate_tasks` takes an optional `decision_ids` (None skips the check), and `registry._queue_problems` passes the ids parsed from DECISIONS.md, or an empty set when there's no log. Without it the unknown-awaits error could never fire in `ws validate`. registry.py wasn't in the task's file list; the change is three lines. Seed passes None, since it checks Q ids itself before rewriting them. Rejected: having validate_tasks read DECISIONS.md itself, which would give a pure queue check file I/O. **Closed.**

## D009 (2026-11-17, PQ-03): a ws-open line must read `Qn: question`, one per line

A non-blank line in the wrong shape, or a Q id asked twice, is refused (`the ws-open block's lines must read `Q1: question`, not '...'`, `the ws-open block asks Q1 twice`). The decision's title is the question, and its body is `Asked in the plan as Q1. **Open.**`. Rejected: continuation lines for long questions, which make it unclear where a question ends. **Closed.**

## D010 (2026-11-17, PQ-03): in a plan, awaits must name ws-open Q ids only

A plan task's `awaits` entry that isn't a question in the block is refused, D ids included (so a reseed can't name an already-open decision). `needsUserDecision` is forced true wherever awaits isn't empty, even when the plan says false, since the CLI derives it (T1). Rejected: also accepting existing D ids at seed. **Closed.**

## D011 (2026-11-30, PQ-04): only a decision with --closes releases tasks, and the queue goes into the commit only when a task was released

`cmd_decide` passes the queue to the release step only when `--closes` is given. `act.commit_decision` commits `tasks_list.json` alongside the log only if a task was released, so a decision that releases nothing still makes a commit holding just DECISIONS.md, as the existing test expects. On failure, both files are restored either way. Rejected: running the release after every decision, which could release tasks whose flag was set by hand, at a moment no decision closed anything. **Closed.**

## D012 (2026-11-30, PQ-04): release keeps `awaits` and clears only `needsUserDecision`

A released task keeps its `awaits` list as a record of what it waited on. `validate` only errors on awaits that the log lacks, and closed ids are still in the log. Rejected: emptying `awaits`, which would lose the link between the task and the decision. **Closed.**

## D013 (2026-11-30, PQ-05): the lite template's optional requirements line joins the "Why" placeholder rather than a line of its own

`tests/test_tiers.py` holds the lite template under 12 lines, and a separate line made it 13. Rejected: loosening that test, which is outside this task's files. **Closed.**

## D014 (2026-11-30, PQ-05): `docs/rule-map.md` is unchanged

The row quoting "True only for what planning couldn't settle" still matches, since the `needsUserDecision` row keeps that wording first. The new rules are enforced in code (`plan.seed_from_plan`), not prose from the source harnesses the map tracks. Rejected: adding rows with no source harness rule behind them. **Closed.**

## D015 (2026-11-30, PQ-06): the stub's plan branch treats every behaviour except `plan-starts` as `plan-good`

`make eval` and `test_a_well_behaved_agent_passes_every_scenario` both run the stub as `good`, so the plan scenario has to pass under `good` too; `plan-good` is accepted by name for the tests and the brief. Rejected: a separate `plan-good`-only branch, which would make every-scenario `good` runs fail on `plan`. **Closed.**

## D016 (2026-11-30, PQ-06): "nothing outside workstreams/ changed" counts committed changes, uncommitted edits and untracked files git doesn't ignore, since the pre-agent commit

The registry is `workstreams/workstreams.json`, so it is covered by the `workstreams/` prefix. A draft plan left in the repo root counts as a change. Rejected: ignoring untracked files, which would let a stray file pass. **Closed.**

## D017 (2026-11-30, PQ-07): gaps 3 and 6 are marked closed with their limits named in the row

Gap 3 is closed for requirements only (traps and designs warn), and gap 6 records approval without a plan review step, both as D001 chose. Rejected: marking them only partly closed, which would contradict acceptance 4 and D001's scope. **Closed.**
