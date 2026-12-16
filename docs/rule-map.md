# Where every rule went

M3 is done when each prose rule in the two source harnesses has a home here: enforced in code, kept as a line in a skill or the protocol, handed to the project, or deliberately deleted. A rule the CLI enforces costs no context, which is where the savings come from.

Rules are restated in my own words. Neither harness's text is copied here.

`tests/test_rule_map.py` checks this file. A `code` row must name something that exists, and a `skill` or `protocol` row must quote text that is really there, so a rule can't be dropped without changing this table.

| Now | Where or why |
|---|---|
| `code` | `module.name` in `src/workstream/` |
| `skill` | `skill-name: "text in it"` |
| `protocol` | `section: "text in it"` |
| `project` | It's a fact about one project or agent, so it goes in config, a runbook or an adapter |
| `deleted` | Why it is no longer needed |

## Planning

| Source | Rule | Now | Where or why |
|---|---|---|---|
| both | The deliverable is a workstream, not code; approval doesn't start anything | skill | ws-plan: "never "start it", even on autopilot" |
| both | Every task starts unstarted, with no bootstrap task marked done | code | tasks.validate_tasks |
| subsonic | Stop if the work duplicates an open workstream | skill | ws-plan: "If this duplicates open work" |
| kotlin | Read the registry, since only it shows closed workstreams | skill | ws-plan: "`ws list --all`" |
| subsonic | Decisions of related past workstreams stay binding | skill | ws-plan: "they stay binding" |
| both | Ask the user only what the code can't answer | skill | ws-plan: "only what the code can't answer" |
| kotlin | Ask one question at a time | deleted | Replaced by rounds: the whole frontier at once, each with a recommended answer |
| new | The planner interviews in rounds, each question with a recommended answer | skill | ws-plan: "Interview in rounds: a round asks every question answerable now (none hangs on one still open), numbered and in that order, each with your recommended answer worded so yes accepts it, and is acted on only once answered. Look facts up with a subagent rather than asking." |
| subsonic | Find traps in real code, with file and line, before designing | skill | ws-plan: "This is the plan's main value" |
| subsonic | Note existing tests that new ones should resemble | skill | ws-plan: "existing tests new ones should resemble" |
| subsonic | Check files near a size limit | project | A project's own check: a `verify` key |
| subsonic | Every design includes how it is tested | protocol | plan-shape: "how it is tested" |
| subsonic | Docs work belongs in the task that changes the thing | skill | ws-plan: "Docs go with the task that changes them" |
| subsonic | One task is one branch and one merge | skill | ws-plan: "One task is one branch and one merge" |
| kotlin | Size a task to one clean session | skill | ws-plan: "sized for one clean session" |
| subsonic | Prefer 3 to 10 tasks; 20 or more is probably two workstreams | skill | ws-plan: "a plan needing 20 or more" |
| kotlin | Acceptance that can't be checked means the task is too vague | skill | ws-plan: "is too vague" |
| kotlin | A task touching many files is too big | skill | ws-plan: "is too big" |
| subsonic | Pick a free task prefix | code | registry.create |
| subsonic | Priority is the real order; phase groups | protocol | task-schema: "the real order" |
| both | Acceptance items are observable facts | protocol | task-schema: "Observable facts" |
| new | Cases are planned: a situation and its outcome, behaviour and not internals | skill | ws-plan: "not internals" |
| new | A task of a kind in `[cases]` states a case | code | tasks.missing_cases |
| new | A case's linked test fails on the base with only the branch's test files laid on top, or passes there for a case that holds | code | verify.run_base |
| new | A case is marked holds only for behaviour that must stay as it is | skill | ws-plan: "only for behaviour that must stay as it is" |
| new | The cases row names holds, `[cases] tests` and the base run | protocol | task-schema: "it must fail there, or pass for a case that holds" |
| subsonic | Tasks editing the same file are chained | code | tasks.validate_tasks |
| subsonic | What a worktree can't do goes in a typed field, never in notes | skill | ws-plan: "never in `notes`" |
| subsonic | Some requirements force foreground, and contradictions are refused | code | tasks._mode_conflict |
| subsonic | The last task is the end-to-end proof | skill | ws-plan: "The last task is the end-to-end proof" |
| subsonic | `needsUserDecision` only for what planning couldn't settle | protocol | task-schema: "True only for what planning couldn't settle" |
| subsonic | Every open task states its release impact, when the workstream ships a release | code | tasks.validate_tasks |
| subsonic | A workstream may skip the release | skill | ws-plan: "`--tier full` if it ships a release" |
| subsonic | `docs` paths must exist | code | tasks.validate_tasks |
| subsonic | The plan is written once and split, not written again | code | plan.seed_from_plan |
| subsonic | No template placeholder survives | code | registry.validate_entry |
| subsonic | The plan is immutable once approved | code | plan.seed_from_plan |
| kotlin | Choose the narrowest folder holding everything the tasks touch | skill | ws-plan: "narrowest folder" |
| kotlin | Workstream names are unique across the repo | code | registry.create |
| kotlin | A queue outside a workstreams folder isn't a workstream | code | registry.discover_queues |
| both | Present the plan compactly | skill | ws-plan: "Present it compactly" |
| kotlin | Write no files before the user approves | skill | ws-plan: "Write no workstream files before the user approves" |
| kotlin | Never invent a validation command | skill | ws-plan: "Never invent a command" |
| kotlin | Lint alone proves nothing | skill | ws-plan: "Lint alone proves nothing" |
| kotlin | Each kind of task must run what it produces | code | tasks._verify_errors |
| kotlin | Take the baseline at planning time, on a clean tree | code | verify.record_baseline |
| kotlin | A failing build on an untouched tree is not a baseline | skill | ws-plan: "that is a broken build" |
| both | Commit the plan as one restore point | skill | ws-plan: "Commit the folder and the registry" |
| both | Then stop; starting is the user's call, in a fresh session | skill | ws-plan: "in a fresh session" |
| kotlin | Delegate planning to a dedicated agent | deleted | Optional, and the choice belongs to the session. It says nothing about the result |
| kotlin | A workstream has a single root task | deleted | Nothing depends on it, and parallel work wants several roots |
| kotlin | Each queue carries its own copy of the protocol steps | deleted | One versioned protocol is the point |
| kotlin | Failure-mode tables in each skill | deleted | Each row is now a gate or a line in this table |

## Claiming and batching

| Source | Rule | Now | Where or why |
|---|---|---|---|
| both | Only actionable tasks can be claimed, all or nothing | code | tasks.claim |
| subsonic | A workstream it depends on must be done first | code | registry.check_claimable |
| subsonic | A paused or closed workstream isn't dispatched until resumed | code | registry.check_claimable |
| subsonic | Commit the claim on the integration branch before workers start | code | act.commit_claim |
| subsonic | Workers branch from the claim commit, or they start from the wrong code | code | worktree.create |
| subsonic | A batch is one phase | code | tasks.batch_problems |
| subsonic | Tasks in a batch don't share files | code | tasks.batch_problems |
| subsonic | Split on the mode field alone | code | worktree.create |
| subsonic | Foreground tasks run alone in the main session, after the batch | skill | ws-run: "Foreground tasks" |
| subsonic | Cap the batch for review load | code | worktree.create |
| subsonic | Ignored dependencies a worktree needs get linked in | project | `[worktree] setup` in the config |
| subsonic | A task needing confirmation isn't dispatched silently | code | graph.actionable |
| kotlin | One open session at a time | deleted | Worktrees replaced the single slot; a claim is the record |
| kotlin | Clock in again after a crash | code | snapshot.health_findings |
| both | Interrupted tasks are dealt with before new work | skill | ws-run: "Leftovers first" |
| subsonic | Never delete a branch holding unmerged commits | code | worktree.remove |
| kotlin | Pre-flight: valid graph, no drift, clean tree | skill | ws-run: "Once, first" |
| kotlin | Say how many tasks this covers before starting | skill | ws-run: "Tell the user how many tasks" |
| subsonic | Invoking the run is the go-ahead for all of it | skill | ws-run: "Starting this skill is the go-ahead" |
| kotlin | Sequential shifts only | deleted | Worktrees and the single writer made parallel safe |

## Working a task

| Source | Rule | Now | Where or why |
|---|---|---|---|
| both | Workers get everything they need in one place | code | brief.render |
| both | Read handoff, progress and decisions in order at start | code | brief.render |
| both | Read cited traps and design sections | code | brief._plan_sections |
| subsonic | Read only decisions that bear on the task | code | decisions.relevant |
| both | One task, then stop | protocol | worker: "Do this task only, then stop" |
| kotlin | Never chain tasks in one context | skill | ws-run: "never chain tasks in one context" |
| kotlin | The declared scope binds every task | code | brief._scope_lines |
| both | Work outside scope is a stop, not a quiet widening | protocol | worker: "the work needs something out of scope" |
| new | On Claude Code, a background worker uses its edit tools and one shell command per call, as it can't ask permission | project | An agent fact, in the claude-code adapter's `[worker] rules`, which the brief labels and the worker file carries |
| subsonic | Workers write code, docs and their own evidence | protocol | worker: "Every other file in a workstream folder" |
| new | Text for a file a worker can't edit goes in its own evidence section | protocol | worker: "under `## Text to apply`" |
| new | That text is tracked at settle and close until it is in its file | code | handoff.texts_to_apply |
| new | Applying that text is the coordinator's job before the next round | skill | ws-run: "apply it and commit before the next round" |
| subsonic | The single writer is enforced, not hoped for | code | gates.tracking_violations |
| both | Check each acceptance item for real and quote it | protocol | worker: "Check each acceptance item for real" |
| new | A result that differs from an acceptance item is proposed as a decision, even if it seems fine | protocol | worker: "goes under Proposed decisions as well as in the proof" |
| new | A worker links a test to each acceptance case, and proposes a change to a case instead of making it | protocol | worker: "Don't change or drop a case" |
| new | A linked test is judged against its approved case in review, as only its exit code was checked | skill | ws-review: "read each linked test against its approved case" |
| new | A worker's linked test must fail on the base unless its case holds | protocol | worker: "each linked test must also fail on the base with only the branch's test files laid on top, unless its case holds" |
| new | Review knows the base run shows a test fails without the change, not that it matches its case | skill | ws-review: "the base run shows a test fails without the change, but not that it matches its case" |
| new | A task review isn't padded with style notes | skill | ws-review: "don't pad it with style notes" |
| new | A whole workstream is reviewed on its integrated range | skill | ws-review: "`ws review --whole -w <id>`" |
| new | The whole review judges against the plan's requirements and end-to-end section: missing or partial, unasked-for, wrong | skill | ws-review: "Judge it against PLAN.md's requirements and its end-to-end section" |
| new | Standards are a separate reviewer with their own protocol section | skill | ws-review: "A separate reviewer, never the spec reviewer, runs it on the same range with `ws protocol standards`" |
| new | Spec and standards findings are never merged or reranked | skill | ws-review: "reported each under its own heading and never reranked together" |
| new | Standards sources come from config, else are discovered and named | protocol | standards: "Name what you used, or that you found none" |
| new | A documented standard overrides the smell baseline | protocol | standards: "A documented standard overrides the baseline below" |
| new | Each smell is a judgement call, reported only where it costs something | protocol | standards: "Each smell is a judgement call, not a violation" |
| new | What tooling enforces isn't reported | protocol | standards: "Skip what tooling enforces" |
| new | The twelve-smell baseline, each with what it is and how to fix it, with attribution | protocol | standards: "adapted from Martin Fowler's *Refactoring* (2nd ed.)" |
| new | A standards violation cites its source and the rule it breaks | protocol | standards: "each citing its source and the rule it breaks" |
| new | A standards smell is labelled possible and quotes the hunk | protocol | standards: "and quoting the hunk" |
| both | Findings already in the baseline aren't the task's to fix or grow | protocol | worker: "don't fix them, and don't add to them" |
| subsonic | Decisions are proposed, never numbered, by workers | protocol | worker: "Never invent a `D` number" |
| both | Don't reopen a settled decision without new evidence | protocol | worker: "Don't reopen a recorded decision" |
| subsonic | Contradicting a decision is a stop | protocol | worker: "it would contradict a decision" |
| subsonic | A trap the plan missed that changes the design is a stop | protocol | worker: "the plan missed something" |
| subsonic | An open question stays marked open in the log | code | decisions.render_entry |
| kotlin | A wrong premise is a stop | protocol | worker: "the task's premise is wrong" |
| subsonic | A `verify` that can't prove acceptance is a stop | protocol | worker: "a `verify` command can't prove what acceptance claims" |
| subsonic | Blocked is committed on the branch and reported | protocol | worker: "commit that, and report" |
| subsonic | Workers don't merge or leave their branch, except a foreground brief's landing step | protocol | worker: "Don't merge" |
| kotlin | Blocking is a correct outcome, surfaced to the user | protocol | stop: "as a decision the user owes" |
| both | Run named commands, not guesses | code | tasks.verify_commands |
| both | Build output stays out of context | code | verify.format_run |
| kotlin | A key passes when nothing is reported beyond the baseline | code | baseline.judge |
| kotlin | A validation flag is the agent's own assertion | code | verify.verify_task |
| both | Rejected options are written down | code | evidence.problems |
| subsonic | Evidence has one shape, started for the worker | code | evidence.skeleton |
| subsonic | Update rule globs and doc pages; doc references must pass | project | A project's own docs step: a `verify` key and its instructions |
| subsonic | Re-read hard constraints before touching named files | project | The project's own instructions, loaded by path |
| kotlin | Doc-comment length budgets | project | Language conventions belong to the project |
| kotlin | One task, one work commit | deleted | A merge commit stands for the whole branch |
| subsonic | Run a baseline check at the start of each session | deleted | Workers verify before anything lands and `settle` re-checks merged code, so a red tree shows up without a ritual. `ws doctor --run` does it on demand |
| kotlin | Check the clock mid-shift | code | cli.cmd_status |
| kotlin | Keep a legacy start and done flow for one-offs | deleted | Two ways to do one thing |

## Landing

| Source | Rule | Now | Where or why |
|---|---|---|---|
| both | A worker's report is a claim, not a fact | skill | ws-run: "A worker's report is a claim" |
| subsonic | Wait to be notified; never poll | skill | ws-run: "never poll" |
| kotlin | Never give a finished worker a second task | skill | ws-run: "never give it a second task" |
| kotlin | Workers run on the coordinator's model unless told otherwise | skill | ws-run: "on your own model" |
| subsonic | The coordinator must be the main session | project | An agent fact, in the generated adapter's notes |
| subsonic | Evidence must exist, with proof per item | code | evidence.problems |
| subsonic | A claimed `verify` must really have run | code | gates.verification_gates |
| kotlin | Validation is judged against what actually landed | code | gates.verification_gates |
| subsonic | Merge sequentially, lowest priority first | code | settle.settle |
| subsonic | A conflict is a stop; don't resolve it by hand | protocol | stop: "Don't resolve conflicts by hand" |
| subsonic | Check the tree after each merge, and stop on red | code | settle._post_merge |
| subsonic | Blocked work stays unmerged on its branch | code | settle._settle_one |
| subsonic | Clean up the worktree and branch after landing | code | settle._clean_up |
| both | A done task must name a real commit | code | tasks.update |
| kotlin | Never rewrite a commit a task points at | code | registry._queue_problems |
| subsonic | Number proposals in merge order and rewrite the evidence | code | settle._number_decisions |
| both | A progress entry per task, newest first | code | settle._progress_entries |
| kotlin | Refuse to settle unless the log and handoff were updated | deleted | `settle` writes both, so they can't be forgotten |
| both | Overwrite the handoff with where things stand | code | handoff.render |
| subsonic | The handoff lists files left mid-edit | deleted | A worker's edits stay in its worktree, and removing one with uncommitted work is refused |
| subsonic | All tracking changes land in one commit | code | settle._record |
| both | Registry counts stay current as a side effect | code | settle._record |
| kotlin | Touching files a task didn't name warns, without blocking | code | gates.out_of_scope |
| kotlin | Dependencies must be done before settling | code | gates.settle_gates |
| kotlin | The tree must be clean | code | settle.check_checkout |
| subsonic | Confirm each phase landed before the next | code | gates.settle_gates |
| both | Report once, with commits and open questions | skill | ws-run: "report once" |
| both | Don't touch anything between rounds | skill | ws-run: "Between rounds, do nothing else" |
| kotlin | If a round makes no progress, stop whatever the agent said | protocol | stop: "A round lands nothing" |
| kotlin | Pass on questions unanswered | protocol | stop: "Pass it on unanswered" |
| kotlin | A `force` flag that downgrades gates | deleted | No gate has one |
| new | `ws update` doesn't mark a task done or start it; settle and claim do | code | cli.cmd_update |
| new | Work landed by a PR or by hand still gets the merged-tree and diff gates | code | settle._check_landed |
| new | Landing by PR goes through `ws settle --commit` | skill | ws-run: "re-checks a PR's merged tree" |
| new | `[gates]` can make leaving `files`, or having no `verify`, stop settle | code | gates._scope_gate |
| new | Under those gates, an open task with no `files` or `verify` is invalid | protocol | task-schema: "an open task with no `files` is invalid" |

## Lifecycle and release

| Source | Rule | Now | Where or why |
|---|---|---|---|
| both | The registry is written only by the CLI | protocol | files: "The CLI only" |
| kotlin | Closing writes a record before deleting anything | code | registry.close |
| kotlin | Closing refuses when the folder holds the registry | code | registry.close |
| kotlin | Drift is reported, never silently repaired | code | registry.reconcile |
| kotlin | Choose a workstream by flag, folder, then the only open one, else refuse | code | cli._resolve_ws |
| kotlin | Reset clears run-time state and never the definitions | code | tasks.reset |
| kotlin | Clear a queue to re-plan the same folder | deleted | Decision record 0004 |
| both | Each fact has one home | protocol | files: "Each fact has one home" |
| subsonic | A task the plan missed needs a decision saying why | skill | ws-coordinate: "`ws decide "..." --why "..."` to say why" |
| new | That decision is logged before the task, and the task names it | code | cli._added_by |
| new | An added task gets the plan's checks and starts as todo | code | tasks.check_new |
| new | `ws add` can't set cases | protocol | task-schema: "`ws add` can't set cases or `expect`" |
| subsonic | Correct a `verify` after reading the proposal | skill | ws-coordinate: "A `verify` a worker found wrong" |
| subsonic | Pausing or abandoning is the user's say-so | skill | ws-coordinate: "only on the user's say-so" |
| subsonic | Closing walks the plan's end-to-end checks | skill | ws-coordinate: "Walk the end-to-end section" |
| new | Closing reviews the whole workstream with two fresh reviewers, one per axis | skill | ws-coordinate: "start two fresh reviewers with the ws-review skill on `ws review --whole -w <id>`, one per axis (spec and standards)" |
| new | Whole-review findings go to the user | skill | ws-coordinate: "Their findings go to the user." |
| new | An accepted finding becomes a fix task through a decision | skill | ws-coordinate: "Each finding the user accepts becomes a fix task: `ws decide` to record it, then `ws add --because <Dnnn>`" |
| new | Fix tasks run with ws-run and the review repeats on the new range | skill | ws-coordinate: "Run them with ws-run, then review again on the new range, until the user is satisfied." |
| new | Closing runs the retro after the whole review | skill | ws-coordinate: "Retro: `ws retro -w <id>` with the ws-retro skill." |
| subsonic | Closing with deferred tasks is the user's call | protocol | stop: "the queue closes with deferred tasks" |
| subsonic | A stuck queue is a stop | protocol | stop: "`ws wave` exits 3" |
| subsonic | The bump is the highest impact among done tasks | code | registry.release_bump |
| subsonic | A major bump is a stop | protocol | stop: "A release would be `major`" |
| subsonic | No impact means no release | skill | ws-coordinate: "`none` means no release" |
| subsonic | A release fix isn't a change to the plan | skill | ws-coordinate: "is not a change to `PLAN.md`" |
| subsonic | Pinned toolchain checks, tags, CI watching, deploy probes, rollback | project | The project's runbook, named in `[release]` |
| subsonic | Clean build caches after a workstream | project | The project's runbook |
| kotlin | Reuse rules and module-specific command notes | project | The project's own instructions |

## Retro

| Source | Rule | Now | Where or why |
|---|---|---|---|
| new | The retro starts from the digest the CLI gathers | skill | ws-retro: "`ws retro -w <id>`: the digest" |
| new | Each entry is read against its evidence and decisions before it counts | skill | ws-retro: "An entry the evidence doesn't bear out is not a pattern." |
| new | A pattern a check can catch becomes a check, test, lint or hook | skill | ws-retro: "**mechanical:** a check, test, lint or hook in the repo's own tooling" |
| new | A pattern only a reviewer can judge becomes a written standard | skill | ws-retro: "**judgement:** a line in a `[review] standards` source" |
| new | Steering pointers are used sparingly, and take wasted tool calls and no-op steps | skill | ws-retro: "Wasted tool calls and no-op steps belong here." |
| new | A check is preferred over a rule | skill | ws-retro: "Prefer a check over a rule" |
| new | Proposals are ranked by how often and how badly they bit | skill | ws-retro: "Rank the proposals by frequency and harm" |
| new | Each proposal cites the digest entries it rests on | skill | ws-retro: "the digest entries it rests on, cited by task" |
| new | Nothing is applied without the owner's OK, each approved change its own commit | skill | ws-retro: "Apply only what the owner approves, each as its own commit." |
| new | The retro skill has its own context budget, apart from the coordinator's | code | audit.RETRO |

## Epics and features

| Source | Rule | Now | Where or why |
|---|---|---|---|
| new | Choose or create the epic and features before creating the workstream | skill | ws-plan: "choose the epic and features this work serves before creating it" |
| new | An epic spec goes to the epic skill, a feature spec to the feature skill | skill | ws-plan: "An epic spec to write or fill goes to the ws-epic skill, a feature spec to ws-feature." |
| new | The epic skill creates a new epic, or fills a proposed epic spec with placeholders | skill | ws-epic: "Either create a new epic, or fill a proposed epic spec that still has placeholders." |
| new | The epic skill hands a feature spec to the feature skill | skill | ws-epic: "A feature spec, new or to fill, goes to the ws-feature skill." |
| new | The epic skill writes the index only through the CLI | skill | ws-epic: "never edit `epics.json` by hand: only the CLI writes the index" |
| new | An epic spec is stored planned only once the user approves its text | skill | ws-epic: "Only after the user approves it, run `ws epic status <ref> planned`" |
| new | The epic skill never plans or creates a workstream | skill | ws-epic: "Never run ws new or create a workstream" |
| new | The feature skill creates or fills one feature | skill | ws-feature: "Create or fill one feature: a new one, or a proposed spec that still has placeholders." |
| new | The feature skill interviews in the owner's order | skill | ws-feature: "in this order: summary, user journeys (at least a happy one), acceptance criteria, functional requirements, technical requirements, then title and epic" |
| new | The epic skill interviews in rounds, each question with a recommended answer | skill | ws-epic: "Interview in rounds: a round asks every question answerable now (none hangs on one still open), numbered and in that order, each with your recommended answer worded so yes accepts it, and is acted on only once answered. Look facts up with a subagent rather than asking." |
| new | The feature skill interviews in rounds, each question with a recommended answer | skill | ws-feature: "Interview in rounds: a round asks every question answerable now (none hangs on one still open), numbered and in that order, each with your recommended answer worded so yes accepts it, and is acted on only once answered. Look facts up with a subagent rather than asking." |
| new | The feature skill writes the index only through the CLI | skill | ws-feature: "never edit `epics.json` by hand: only the CLI writes the index" |
| new | A feature spec is stored planned only once the user approves its text | skill | ws-feature: "Only after the user approves it, run `ws epic status <ref> planned`" |
| new | The feature skill never plans or creates a workstream | skill | ws-feature: "Never run ws new or create a workstream" |
| new | Under `[epics] required`, every workstream links an epic | code | registry.link_problems |
| new | A spec ref in a plan that doesn't resolve, or names an unlinked feature, warns | code | plan.spec_ref_warnings |
| new | A worker's brief carries its epics' and features' rules | code | brief.render |
| new | The index is written by the CLI, and only close marks a feature done | protocol | files: "only `ws close` marks a feature done" |
| new | A done feature's status can't be changed by hand | code | epics.set_status |
| new | Specs are edited on the integration branch, never on a task branch | protocol | files: "Anyone, on the integration branch; never a task branch" |
| new | No task branch changes the epics folder | code | gates.tracking_violations |
| new | File edits to the index are refused; spec text isn't | code | hook._writer_of |
| new | Closing names each linked feature as done or left open | skill | ws-coordinate: "`--done <epic>/<feature>` for what it implemented" |
| new | Close refuses an unnamed linked feature, or a named unlinked one | code | registry.close_plan |
| new | Features linked after close are settled with `--record` | skill | ws-coordinate: "`ws close -w <id> --record` takes the same flags" |

## Wayfinding

| Source | Rule | Now | Where or why |
|---|---|---|---|
| new | A map is worked one ticket a session; research tickets may run alongside it | skill | ws-wayfind: "One ticket a session, research excepted" |
| new | Never a second ticket in one session | skill | ws-wayfind: "Never a second ticket in a session." |
| new | A HITL ticket is resolved only with the user; the agent never answers for them | skill | ws-wayfind: "Resolve a grilling or prototype ticket only with the user, in rounds as above; never answer for them." |
| new | Grilling and prototype tickets need the user | protocol | map-shape: "HITL: `requires` lists `user`" |
| new | Wayfinding never builds the destination, even when asked to carry on | skill | ws-wayfind: "never build the destination, even if asked to carry on" |
| new | A finished map is closed and handed off to the skill its Destination names | skill | ws-wayfind: "Then hand off to ws-epic, ws-feature or ws-plan, as the Destination says, in a fresh session." |
| new | ws-run doesn't work a decide map: it points to ws-wayfind and stops | skill | ws-run: "A decide-tier workstream is a map, worked with ws-wayfind: say so and stop before claiming anything." |
| new | Planning sends work whose destination isn't clear yet to ws-wayfind | skill | ws-plan: "Work whose destination isn't clear yet goes to ws-wayfind" |
