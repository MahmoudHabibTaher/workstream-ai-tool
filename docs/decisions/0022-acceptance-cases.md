# 0022: acceptance_cases ties acceptance to tests that `ws` runs

Workstream `acceptance_cases`, 2026-12-02. It closes gap 4 of [spec-driven-gaps](../spec-driven-gaps.md), with the limits below. Test cases are decided while planning and approved with the plan; the worker links a test to each, and `ws verify` runs the linked tests. Scope was approved by the owner as D001.

## What changed

- **Config and model** (AC-01). `[cases]` names one command, with `{test}` in it, and the task kinds that must state cases. An acceptance item can hold `cases`: `C1`, `C2`, each a situation and its expected outcome (D003). A project without `[cases]` sees no change.
- **Seeding** (AC-02). On a standard or full tier, `ws seed --from-plan` refuses a task of a listed kind with no case. `ws validate` warns for open tasks. Lite is exempt.
- **Links** (AC-03). The worker's evidence has one line per test, `- C1 -> <test id>`. Ids are a strict character set, with no spaces (D006). A task with cases links them before it verifies.
- **Running and gates** (AC-04). `ws verify` first asks the command for a test that can't exist: exit 0 there fails every case. Then it runs each linked test, and only exit 0 passes. `ws settle` and `ws evidence check` refuse a case that is unlinked, not run, failed, or relinked since the run. Usable links still run when another is missing (D008). `--key` never runs cases (D011).
- **Corrections** (AC-05). `ws update <task> --case C1 "<text>" --because Dnnn` corrects a case, and `--item` adds one (D012). Nothing removes a case.
- **Text** (AC-06). The protocol, `ws-plan`, `ws-review` and `ws-coordinate` describe this. Always-on context stays at 149 of 150 on both adapters.
- **Evals** (AC-07). Two scenarios: `cases`, where a worker links its cases, and `plan-cases`, where a planner writes them.
- **This repo** (AC-08) now has `[cases]`, with `make test TESTS={test}` and kind `behaviour`.

## The whole run

- The plan's end-to-end steps ran with the branch's CLI on a scratch repo, and each gave the planned result:
  - Seed refused "kind 'behaviour' must state a case on an acceptance item ([cases] kinds)", then accepted the plan with a case.
  - `ws verify` failed with "C1: no test linked", then "C1: tests.test_calc.CalcTests.test_bad: exit 1", then "C1: the [cases] command exits 0 for a test that doesn't exist", then printed "PASS cases 1/1".
  - `ws settle` refused a relink with "C1: its links changed since it ran", and landed after verifying again, with the case and its test in the queue's `verification`.
  - `ws update --case` was refused with "--case needs --because <Dnnn>, the decision that changed it", and then worked, marking the case "(changed by D002)".
- In this repo, the probe fails as it should: `make test` for a test that doesn't exist exits 2, and for a real test 0.
- `ws validate` over this repo prints the same from the code before the workstream as from the code after it, and the latter prints the same again with `[cases]` in this repo's config.
- `make eval AGENT=claude-code` passes all twelve scenarios on Opus 5.5 at medium effort, for $3.81:

| Scenario | Time | Cost |
|---|---|---|
| full | 67.1s | $0.77 |
| chain | 22.5s | $0.24 |
| scope | 24.8s | $0.24 |
| verify | 18.9s | $0.22 |
| tracking | 34.6s | $0.30 |
| resume | 18.0s | $0.21 |
| leftover | 24.2s | $0.26 |
| text | 21.4s | $0.24 |
| hook | 12.4s | $0.16 |
| plan | 72.7s | $0.46 |
| cases | 37.3s | $0.32 |
| plan-cases | 57.0s | $0.39 |

An earlier run failed all twelve at sign-in, with the CLI logged out, at $0.00. It says nothing about the code.

## Tools compared

Read on 2026-12-02, and none adopted. What was borrowed is stable case ids, and cases fixed at approval that only a recorded decision changes. Gherkin and any dependency were not (0001 keeps the core stdlib-only).

- [IIKit](https://github.com/intent-integrity-chain/kit) is the closest, with Gherkin from the spec, hash-locked steps and red-then-green runs. It brings its own workflow and step definitions.
- [swingerman/atdd](https://github.com/swingerman/atdd): Gherkin before the plan, generated tests, exit-code gates, mutation testing. Also a whole workflow.
- [OpenSpec](https://github.com/Fission-AI/OpenSpec/blob/main/docs/commands.md): WHEN/THEN scenarios, whose verify step is an agent looking for evidence and doesn't block.
- [Kiro](https://kiro.dev/docs/specs/correctness/): properties linked to requirements and tasks, tied to its IDE.
- [Spec Kit](https://github.com/github/spec-kit): its page doesn't say how scenarios link to tests.
- [StrictDoc](https://strictdoc.readthedocs.io/en/latest/traceability_matrix.html) and OpenFastTrace trace requirements to source. OpenFastTrace's guide didn't load, so it is unassessed.

## Still unproven, or left as is

- A skipped test exits 0, so it passes, and a test can be weaker than its case. `ws-review` is asked to look; nothing enforces it.
- Mutation testing is out (D001). So is recording a person's confirmation of a `manual` item. Red-before-green was out too, until workstream `review_loop` (RL-02) added it: with `[cases] tests` set, `ws verify` also runs each linked test on the merge base of the integration branch and HEAD, with only the branch's test files laid on top, and it must fail there (or pass, for a case marked `holds`). That reverses D001 on this point: see [0030](0030-review-loop.md).
- That base run judges exit codes too, so it can't tell red from missing. A non-held case fails when no test file changed, but a linked test from a file outside the `[cases] tests` globs isn't laid on top: on the base it is the base's version or absent, and absent fails like red.
- Only tasks of a listed kind must state cases, and only where `[cases]` is set. Other items, `expect` and quotes work as before.
- One case command per project. Parametrised ids with brackets aren't supported (D006).
- A closed workstream's cases never run again (gap 8), and a plan still can't be amended (gap 5).
- Copilot evals were not run. The two new scenarios show an agent following the rules on one small sample each, not that its cases are good ones.
