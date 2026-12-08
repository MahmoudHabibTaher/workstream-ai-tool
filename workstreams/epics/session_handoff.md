# Session handoff

**State:** 12/12 done on `main` at `2758f93`, as of 2026-12-08.

**Just landed:** EP-09 (`2758f93dcc`)

**Text to apply:**
- EP-07: .workstream/adapters.json (evidence/EP-07.md)

**Next:** The queue is finished; `ws close` closes the workstream.

**Gotchas:**
- EP-09: - The backfill is applied by the coordinator on `main` at close, on the owner's yes (T3): run `backfill.sh` below from the project root with `backfill_specs.py` beside it, commit, then close this workstream with `ws close -w epics --done core/specs`.
- A second workstream recording `--done` on a feature that is already done passes without a check (core/planning, core/landing, the views features).
- `ws commit` committed W1-02's spec edit on the scratch task branch; only settle stopped it (EP-04's follow-up, still open).

### backfill.sh

```sh
#!/bin/sh
# Backfill this repo's workstreams into epics and features (EP-09). Run on the integration
# branch from the project root. Spec text is filled by backfill_specs.py before any feature is
# marked done, since a done spec may not keep template placeholders.
set -e

# 1. Epics and features
ws epic new core --title "The ws CLI" --summary "Planning, claiming, landing and closing workstreams from one CLI."
ws epic new core/setup --title "Project setup" --summary "ws init finds out what works by running it, and ws doctor says what's wrong."
ws epic new core/planning --title "Planning" --summary "Plans cite requirements, record approval, hold tasks on open questions, and state test cases."
ws epic new core/landing --title "Landing gates" --summary "Settle's gates check evidence, verification and scope, and nothing walks round them."
ws epic new core/specs --title "Epics and features" --summary "Project-level specs that workstreams link to; closing records which features a workstream built."
ws epic new agents --title "Agent integrations" --summary "Each agent gets the skills from one source, and real agents are measured."
ws epic new agents/adapters --title "Adapters" --summary "ws adapt writes each agent's skills, worker and hook from one source."
ws epic new agents/measurement --title "Measurement" --summary "Imports, transcript measurement, pilots and evals that judge real agents."
ws epic new views --title "Views" --summary "UIs over the ws CLI: the Claude Code pane, the web UI and the IDE plugins."
ws epic new views/claude-pane --title "Claude Code pane" --summary "The workstreams pane in Claude Code, shipped as a plugin."
ws epic new views/web --title "Web UI" --summary "ws serve and a browser UI over the snapshot."
ws epic new views/vscode --title "VS Code extension" --summary "A native VS Code extension over the ws CLI."
ws epic new views/jetbrains --title "JetBrains plugin" --summary "A native IntelliJ Platform plugin over the ws CLI."

# 2. Spec text (Description, one requirement, one criterion, rules)
python3 "$(dirname "$0")/backfill_specs.py"

# 3. Links: every workstream to an epic, and to the feature it built
ws link -w project_adaptation --feature core/setup
ws link -w plan_quality --feature core/planning
ws link -w acceptance_cases --feature core/planning
ws link -w gate_gaps --feature core/landing
ws link -w gate_bypasses --feature core/landing
ws link -w run_feedback --epic core
ws link -w left_open --epic core
ws link -w loose_ends --epic core
ws link -w mbz_feedback --epic core
ws link -w tidy_up --epic core
ws link -w agent_adapters --feature agents/adapters
ws link -w copilot_followups --feature agents/adapters
ws link -w pilots --feature agents/measurement
ws link -w claude_pane --feature views/claude-pane
ws link -w pane_ux --feature views/claude-pane
ws link -w web_ui --feature views/web
ws link -w vscode_extension --feature views/vscode
ws link -w vscode_ux --feature views/vscode
ws link -w vscode_followups --feature views/vscode
ws link -w jetbrains_plugin --feature views/jetbrains
ws link -w jetbrains_ux --feature views/jetbrains
ws link -w epics --feature core/specs

# 4. Close records for the closed workstreams that built a feature (D026)
ws close -w project_adaptation --record --done core/setup
ws close -w plan_quality --record --done core/planning
ws close -w acceptance_cases --record --done core/planning
ws close -w gate_gaps --record --done core/landing
ws close -w gate_bypasses --record --done core/landing
ws close -w agent_adapters --record --done agents/adapters
ws close -w copilot_followups --record --done agents/adapters
ws close -w pilots --record --done agents/measurement
ws close -w claude_pane --record --done views/claude-pane
ws close -w pane_ux --record --done views/claude-pane
ws close -w web_ui --record --done views/web
ws close -w vscode_extension --record --done views/vscode
ws close -w vscode_ux --record --done views/vscode
ws close -w vscode_followups --record --done views/vscode
ws close -w jetbrains_plugin --record --done views/jetbrains
ws close -w jetbrains_ux --record --done views/jetbrains

# 5. Require an epic from now on
python3 - <<'EOF'
from pathlib import Path
p = Path(".workstream/config.toml")
t = p.read_text()
assert "\n[epics]" not in t, "an [epics] section already exists"
p.write_text(t.rstrip("\n") + '\n\n[epics]\ndir = "epics"\nrequired = true\n')
EOF
ws validate
```

### backfill_specs.py

```python
"""Fill the backfilled feature specs (EP-09). Each rule is a lasting one from the scope rule of
a workstream that built the feature; workstream-only scope rules ("fix only your task") are left
out. Run from the project root after `ws epic new` scaffolds the specs."""
from pathlib import Path

OPEN, CLOSE = "{" * 2, "}" * 2  # a template slot's delimiters

SPECS = {
    "core/setup": (
        "`ws init` detects the stack, runs its likely commands on a clean tree and writes to the config only what it saw work. `ws doctor` checks the setup at any time. Built by project_adaptation.",
        "ws init writes only commands it saw work", "On a fresh repo, `ws init` then `ws doctor` exits 0",
        ["Nothing names a stack in Python or depends on a tool being installed"]),
    "core/planning": (
        "An approved plan cites its requirements, records who approved it, holds tasks on open questions until answered, and states behaviour cases a worker can't change. Built by plan_quality and acceptance_cases.",
        "Every task cites the requirements it serves, and every requirement has a task", "`ws seed --from-plan` refuses a plan with an uncited requirement",
        ["Checks on plans are mechanical; nothing judges prose",
         "Cases are judged by exit code alone, and a project without [cases] behaves as before"]),
    "core/landing": (
        "`ws settle` is the only way a task becomes done: it checks evidence, verification, tracking files and scope, merges, and re-runs checks when other work landed first. Built by gate_gaps and gate_bypasses.",
        "No command marks a task done without settle's gates", "`ws update <task> --status done` is refused naming settle",
        ["Only ws settle marks a task done"]),
    "core/specs": (
        "Epics and features are specs in `epics/` that workstreams link to. `ws close` records which features a workstream implemented, and a worker's brief carries the rules of its features. Built by epics.",
        "Closing a workstream names each linked feature as done or left open", "`ws close` refuses while a linked feature is unnamed",
        ["No task branch writes the epics folder", "Only ws close marks a feature done"]),
    "agents/adapters": (
        "`ws adapt <agent>` writes each agent's skills, worker definition and hook from one source, and `--check` says when a copy is stale. Built by agent_adapters and copilot_followups.",
        "Every agent's skills come from src/workstream/assets", "`ws adapt claude-code --check` exits 0 on a current checkout",
        ["No agent's name in Python or the skills", "Nothing in make test starts a real agent"]),
    "agents/measurement": (
        "Imports of both source formats, transcript measurement and pilots that report whether the tool saves context on real work. Built by pilots.",
        "Context use on real work is measured and reported", "`ws audit context` prints each role's load and its limit",
        ["Measure on real work, and build only what the measurement needs"]),
    "views/claude-pane": (
        "The workstreams pane in Claude Code, shipped as a plugin, with Tasks, Graph and Overview screens and pre-flight before a prompt. Built by claude_pane and pane_ux.",
        "The pane shows the registry and tasks from the ws CLI", "Opening the pane on a project lists its workstreams",
        ["Every fact comes from the ws CLI and every write from ws act", "Tied to no project"]),
    "views/web": (
        "`ws serve` and a browser UI: registry, wave lanes, task detail, review, health and context budget. Built by web_ui.",
        "ws serve shows the snapshot in a browser", "`ws serve` prints a loopback URL that loads the registry",
        ["Every fact comes from Python and every write goes through act.act"]),
    "views/vscode": (
        "A native VS Code extension with linked views for the registry, tasks, review, health and budget, and a launch flow. Built by vscode_extension, vscode_ux and vscode_followups.",
        "The extension shows the registry and tasks from the ws CLI", "`make test-vscode` passes",
        ["Native VS Code views only", "Every fact comes from the ws CLI and every write from ws act"]),
    "views/jetbrains": (
        "A native IntelliJ Platform plugin, master-detail with a launch dialog, for IntelliJ IDEA and Android Studio. Built by jetbrains_plugin and jetbrains_ux.",
        "The plugin shows the registry and tasks from the ws CLI", "`make test-jetbrains` passes",
        ["Every fact comes from the ws CLI and every write from ws act", "Repo text is shown as text"]),
}

for ref, (description, requirement, criterion, rules) in SPECS.items():
    epic, feature = ref.split("/")
    path = Path("epics") / epic / f"{feature}.md"
    text = path.read_text()
    filled = {
        "DESCRIPTION": description,
        "REQUIREMENTS": f"### R1: {requirement}",
        "ACCEPTANCE": f"### AC1: {criterion}",
        "RULES": "\n\n".join(f"### RULE{i}: {rule}" for i, rule in enumerate(rules, 1)),
    }
    for slot, value in filled.items():
        start = text.index(OPEN + slot)
        end = text.index(CLOSE, start) + 2
        text = text[:start] + value + text[end:]
    assert OPEN not in text, ref
    path.write_text(text)
    print(f"filled {path}")
```
