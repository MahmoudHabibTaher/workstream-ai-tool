# Workstream

A tool for running large bodies of work with coding agents: a task graph kept in your repo, executed in clean contexts, verified by commands rather than claims. It works with any project and framework.

**Status:** early development. The CLI runs a workstream end to end, and real Claude Code and Copilot CLI agents have each completed a small sample workstream through it. On a real Rust project it landed five tasks with workers carrying 60% less context over a session ([the results](docs/pilot-results.md)). Copilot CLI has only run the sample. Four UIs exist: [a pane for Claude Code](ui/mod/README.md), [a web UI](ui/web/README.md), [a VS Code extension](ui/vscode/README.md) and [a JetBrains plugin](ui/jetbrains/README.md) for IntelliJ IDEA and Android Studio.

## Try it

Needs Python 3.11+ and git. No other dependencies.

```bash
PYTHONPATH=src python3 -m workstream --help
```

```bash
make test
```

`make test-real` also adopts small real projects with whichever toolchains you have installed.

## Set up your agent

`ws` must be on your PATH, for example with `uv tool install .` from this repo. Then, in your project:

```bash
ws adapt claude-code
```

```bash
ws adapt copilot-cli
```

Add `--hook` to deny direct edits to tracking files.

Claude Code ignores a project's `.claude/settings.json` until someone has accepted the trust dialog there, so open the project interactively once before running it headless. Without those rules, background workers are denied the commands they need.

`make eval AGENT=<agent>` runs real agents against a sample repo, under your own login and with a spend cap per scenario. It defaults to Opus 5.5 on medium effort, which took $0.79 for the full scenario on Claude Code, and 53 Copilot credits when that last ran. All fourteen scenarios took $4.55 on Claude Code. [Decision 0008](docs/decisions/0008-agent-adapters.md) has the results, and [decision 0024](docs/decisions/0024-epics.md) the latest run.

A project with older workstream files can bring them across with `ws import`, a dry run until you add `--write`.

`ws audit usage` reads your agents' own transcripts and reports what sessions really carried, per role, as numbers only.

[The pane](ui/mod/README.md) shows a project's workstreams beside the chat in Claude Code, through `/workstreams`. `ws root`, `ws snapshot`, `ws review` and `ws act` are what it runs, and what any other UI should.

[The web UI](ui/web/README.md) is the same view in a browser, with review screens first:

```bash
ws serve
```

It needs nothing but `ws`: no Node, no build. It listens on localhost only, and writes only through `ws act`, which refuses a stale write.

[The VS Code extension](ui/vscode/README.md) shows the same facts in VS Code's own trees, Problems panel and diff editor, and starts your agent in a terminal. Install it with `make vscode-install`.

## How a workstream runs

```bash
ws init
```

That detects the stack, runs its likely commands on your clean tree, and writes to the config only what it saw work. Existing lint findings are recorded so they don't block anyone, and anything broken stays as a comment with the reason. `ws doctor` checks the setup at any time.

```bash
ws new my_work --title "My work" --summary "The outcome." --prefix MW
```

```bash
ws seed -w my_work --from-plan approved-plan.md --approved-by "Your Name"
```

```bash
ws baseline record
```

A small job can use `--tier lite`, and one that ships a release `--tier full`. An idea whose destination isn't clear yet is charted first with the ws-wayfind skill as `--tier decide`: a map of decision tickets, resolved one a session, that ends by handing off to a plan rather than building anything. Commit that, then repeat until `ws wave` exits 2. The coordinator runs these:

```bash
ws claim --commit MW-01 MW-02
```

```bash
ws worktree create MW-01 MW-02
```

Each worker is told one thing: run `ws brief MW-01` and follow it. The brief says where to work and how to finish, with `ws verify`, `ws evidence new` and `ws evidence check`. When the workers report:

```bash
ws settle MW-01 MW-02
```

That checks each task's evidence and verification, merges it, re-runs its checks if other work landed first, and numbers proposed decisions. It then updates the queue, progress log, handoff and registry, and cleans up. Before closing, two fresh reviewers read the whole workstream with `ws review --whole`, one against the plan and one against the repo's standards; each finding you accept becomes a fix task. Then `ws retro` gathers what went wrong for the ws-retro skill to turn into proposals, which it applies only with your OK. Close the workstream with `ws close`.

Settle is the only way a task becomes done. `ws update` won't mark one done or in progress. Work merged by a PR or by hand lands with `ws settle MW-01 --commit <hash>`, which still checks the merged tree and the task's diff. A task the plan didn't foresee needs a decision first: `ws decide`, then `ws add --because <Dnnn>`. It gets the same checks as the plan's tasks. Leaving a task's `files`, or having no `verify`, only warns by default. Set `scope = "block"` and `verify = "block"` under `[gates]` to make them stop settle.

### Epics and features

Epics and features are project-level specs that workstreams link to. They live in `epics/`: an index, `epics.json`, and a Markdown spec for each, `epics/<epic>/EPIC.md` and `epics/<epic>/<feature>.md`, whose `### RULEn:` rules every linked task's brief carries.

```bash
ws epic new core --title "Core" --summary "What it is for."
```

```bash
ws epic new core/login --title "Login" --summary "What it does."
```

`ws epic list` shows the tree with each status and its linked workstreams, and `ws epic show core/login` shows one. A workstream links at creation with `ws new ... --feature core/login`, which links its epic too, or later with `ws link -w my_work --feature core/login`. Set `required = true` under `[epics]` and every workstream must link an epic. A plan can cite a rule as `core/login#R1`, and `ws validate` warns when the ref doesn't resolve.

Spec text is edited on the integration branch, never on a task branch: settle stops a branch that changes `epics/`. Only `ws close` marks a feature done. It refuses until each linked feature is named, with `--done core/login` or `--leave-open core/login`. A feature linked after its workstream closed is settled with `ws close -w my_work --record --done core/login`.

The Claude Code pane, the web UI (`ws serve`), VS Code and IntelliJ each draw the epic tree and open specs. They also create features, set a status, and link and unlink workstreams, all through `ws act`, which commits `epic <ref>: … (ws act)` and refuses a write whose view went stale. [Decision 0025](docs/decisions/0025-epic-views.md) has what was checked on each. Each surface states the id rule when it asks for an id and refuses a bad one before the title, keeps a write's warning on screen as a warning, and redraws on an uncommitted change to the epics index; the pane's pause, resume, unclaim and sync pin the revisions their confirm opened with. [Decision 0026](docs/decisions/0026-epic-followups.md) has what was seen on each, and what stays open.

The rules agents follow are in the skills and in `ws protocol`, and `ws audit context` fails if any role grows past its limit. A project's commands, branches and merge style live in `.workstream/config.toml`; [config.py](src/workstream/config.py) documents every key.

## Layout

| Path | What it holds |
|---|---|
| `src/workstream/` | The `ws` CLI: state, graph, registry, verify, brief, settle, worktrees, snapshot, guarded writes, review |
| `src/workstream/assets/` | The protocol and the eight skills: ws-plan, ws-coordinate, ws-run, ws-review, ws-retro, ws-epic, ws-feature and ws-wayfind |
| `src/workstream/assets/web/` | The web UI's files, served as they are |
| `schema/` | JSON Schemas for the files and the `snapshot` read model |
| `docs/plan.md` | The build plan and its milestones |
| `docs/harness-comparison.md` | The comparison this tool's design rests on |
| `docs/rule-map.md` | Where every rule from the source harnesses went |
| `docs/decisions/` | Decision records |
| `ui/` | The UIs' guides, and the Claude Code pane |
| `tests/` | Standard-library `unittest` suite |
