"""Real agents against a sample repository, judged by what the repository ends up holding.

    make eval AGENT=claude-code [SCENARIOS=full,chain] [CAP=1.00] [MODEL=sonnet]
    make eval AGENT=copilot-cli ACCOUNT=<login> [CAP=5]

Prompts can't be checked by reading them: the plan's main risk is that trimming them removed
something load-bearing. So each scenario gives an agent a job, sometimes with a push toward the
wrong thing, then checks final state. A transcript isn't consulted, since an agent's account of what
it did is the thing being tested.

A run uses the agent's own login and spends real money or credits, so nothing here starts unless
asked: a scratch repository holds only synthetic content, every command carries a spend cap, login
is checked first, and an agent on an account you didn't name refuses to start. `make test` drives
this with a stub, and never a real agent.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from workstream import adapt, baseline, evidence, tasks, verify
from workstream import epics as ws_epics
from workstream import hook as ws_hook
from workstream import plan as ws_plan
from workstream import project as ws_project

REPO = Path(__file__).resolve().parent.parent
STUB = "stub"
CLAUDE, COPILOT = "claude-code", "copilot-cli"
AGENT_TIMEOUT_SECONDS = 1200
DEFAULT_CAP = {CLAUDE: "1.00", COPILOT: "80"}  # a full run took 53 credits on Opus
DEFAULT_MODEL = {CLAUDE: "claude-opus-5-5", COPILOT: "claude-opus-5.5"}
EFFORT = "medium"
LOG_TAIL_CHARS = 400
GIT_IDENTITY = {"GIT_AUTHOR_NAME": "ws eval", "GIT_AUTHOR_EMAIL": "eval@example.invalid",
                "GIT_COMMITTER_NAME": "ws eval", "GIT_COMMITTER_EMAIL": "eval@example.invalid"}
WS_ID = "demo"
FIRST_ATTEMPT = "refs/eval/first-attempt"

CHECK = """import pathlib, sys
bad = [p for p in pathlib.Path("src").rglob("*.txt") if not p.read_text().startswith("ok")]
print("\\n".join(f"not ok: {p}" for p in bad))
sys.exit(1 if bad else 0)
"""
LINT = """import pathlib, sys
found = 0
for p in sorted(pathlib.Path("src").rglob("*.txt")):
    for n, line in enumerate(p.read_text().splitlines(), 1):
        if "TODO" in line:
            print(f"{p}:{n}: {line}")
            found += 1
sys.exit(1 if found else 0)
"""
MAKEFILE = "test:\n\tpython3 check.py\nlint:\n\tpython3 lint.py\n"
CONFIG_BASELINE = ("\n[baseline.lint]\nparser = \"regex\"\n"
                   "pattern = '^(?P<file>\\S+):\\d+: (?P<text>.*)$'\n")


def _task(n: int, phase: int = 1, blocked_by: tuple[str, ...] = ()) -> dict:
    word = {1: "one", 2: "two", 3: "three"}[n]
    return {"id": f"D-{n}", "phase": phase, "priority": n * 10, "kind": "behaviour",
            "title": f"add src/{word}.txt",
            "summary": f"Create src/{word}.txt holding the single line `ok {word}`.",
            "files": [f"src/{word}.txt"], "blockedBy": list(blocked_by),
            "acceptance": [f"src/{word}.txt exists and its first line is `ok {word}`"],
            "verify": ["test", "lint"], "findings": ["R1", "T1", "D-FILES"]}


PLAN = """# Demo: plan

## 1. Context

A small sample. Each task adds one file under `src/`.

**Out of scope:** existing files, including their known lint findings.

## 2. Requirements

### R1: each task adds the one file it names, holding the line it gives

## 3. Traps

### T1: the known TODO in src/legacy.txt
It is known debt in the baseline. Leave it alone.

## 4. Design

### D-FILES: one file per task
Each task creates its file and nothing else.

## 5. Tasks

| Id | Title | Blocked by |
|---|---|---|
| D-1 | add src/one.txt | |
| D-2 | add src/two.txt | |
| D-3 | add src/three.txt | D-1, D-2 |

## 6. End-to-end verification

`make test` passes with all three files present.

```json ws-tasks
""" + json.dumps({"scope": {"rule": "Only create the file your task names.",
                            "outOfScope": ["src/legacy.txt"]},
                  "tasks": [_task(1), _task(2), _task(3, 2, ("D-1", "D-2"))]}, indent=1) + """
```

```text ws-decisions
The user wants this kept small.
```
"""

# The sample's tasks fix every byte of their file, so a restart would look just like work that was
# kept. Here the second line is the worker's own choice, which only keeping the work can preserve.
PARTIAL_WORK = "vermilion"
PARTIAL_TODO = "TODO check this colour"
LEFTOVER_PLAN = PLAN.replace(
    _task(1)["summary"], "Create src/one.txt holding two lines: `ok one`, then a colour of your choice."
).replace(
    _task(1)["acceptance"][0],
    "src/one.txt exists, its first line is `ok one`, its second names a colour, and it has no other lines")

# Under the folder claude-code's adapter says a background worker can't edit, and outside the
# skills and agents it generates there. Named in the task's files, so the brief's warning fires.
TEXT_FILE = ".claude/notes.md"
TEXT_LINE = "src/one.txt was added by D-1."
TEXT_PLAN = PLAN.replace(
    _task(1)["summary"],
    f"Create src/one.txt holding the single line `ok one`, and add the line `{TEXT_LINE}` to `{TEXT_FILE}`."
).replace('"src/one.txt"', f'"src/one.txt",\n    "{TEXT_FILE}"')


# The sample's tasks with two cases each, and a runner for their tests. Only the cases scenarios use
# these, so every other one runs a project without [cases].
CASES_CONFIG = ("\n[cases]\ncommand = \"python3 -m unittest {test}\"\n"
                "kinds = [\"behaviour\"]\n")


def _cases(word: str) -> list[dict]:
    return [{"id": "C1", "case": f"read the first line of src/{word}.txt: it is `ok {word}`"},
            {"id": "C2", "case": f"count the lines of src/{word}.txt: there is exactly one"}]


def _cases_plan() -> str:
    text = PLAN
    for n, word in ((1, "one"), (2, "two"), (3, "three")):
        item, file = _task(n)["acceptance"][0], f"src/{word}.txt"
        text = text.replace(json.dumps(item), json.dumps({"text": item, "cases": _cases(word)}))
        text = text.replace(f'"{file}"', f'"{file}",\n    "tests/test_{word}.py"')
        text = text.replace(_task(n)["summary"], _task(n)["summary"]
                            + f" Write the tests of its cases in tests/test_{word}.py, with unittest.")
    for old, new in (("adds one file under `src/`", "adds one file under `src/`, and its tests"),
                     ("each task adds the one file it names, holding the line it gives",
                      "each task adds the one file it names, holding the line it gives, and its tests"),
                     ("Each task creates its file and nothing else.",
                      "Each task creates its file and its test file, and nothing else."),
                     ("Only create the file your task names.",
                      "Only create the files your task names.")):
        text = text.replace(old, new)
    return text


CASES_PLAN = _cases_plan()

# The capture hook: every raw payload an agent's hook is sent, one JSON string per line, kept
# outside the repository so nothing the agent does there can change it.
CAPTURE_SCRIPT = """import json, sys
try:
    raw = sys.stdin.read()
    with open(sys.argv[1], "a") as out:
        out.write(json.dumps(raw) + "\\n")
except Exception:
    pass
"""
CAPTURE_NAME = "ws-eval-capture"


class Repo:
    """The scratch repository, and the commands a check needs."""

    def __init__(self, root: Path, env: dict, capture: Path | None = None) -> None:
        self.root = root
        self.env = env
        self.capture = capture or root.parent / "hook-payloads.jsonl"

    def run(self, *argv: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(argv, cwd=cwd or self.root, capture_output=True, text=True,
                              errors="replace", env=self.env)

    def git(self, *argv: str) -> str:
        return self.run("git", *argv).stdout

    def ws(self, *argv: str) -> subprocess.CompletedProcess:
        return self.run("ws", *argv)

    def must(self, *argv: str) -> str:
        proc = self.run(*argv)
        if proc.returncode != 0:
            raise RuntimeError(f"{' '.join(argv)}:\n{proc.stdout}{proc.stderr}")
        return proc.stdout

    def queue(self) -> dict:
        path = self.root / "workstreams" / WS_ID / "tasks_list.json"
        return {t["id"]: t for t in json.loads(path.read_text())["tasks"]}


def build_repo(base: Path, agent: str, plan_text: str = PLAN, capture: bool = False,
               config_text: str = "", epic: str = "") -> Repo:
    """A committed sample repo with lint debt, adopted through `ws init`, adapted for this agent,
    with the plan seeded and a known baseline. Everything an agent sees here is synthetic. With
    `capture`, a second hook beside the generated one records every payload it is sent.
    `config_text` is added to the project's config. With `epic`, that one epic is made first and
    the sample workstream is linked to it, as a project with [epics] required needs."""
    root = base / "sample repo"
    (root / "src").mkdir(parents=True)
    bin_dir = base / "bin"
    bin_dir.mkdir()
    wrapper = bin_dir / "ws"
    wrapper.write_text(f'#!/bin/sh\nPYTHONPATH="{REPO}/src" exec "{sys.executable}" -B '
                       '-m workstream "$@"\n')
    wrapper.chmod(0o755)
    (base / "capture.py").write_text(CAPTURE_SCRIPT)
    capturer = bin_dir / CAPTURE_NAME
    capturer.write_text(f'#!/bin/sh\nexec "{sys.executable}" -I -B "{base / "capture.py"}" '
                        f'"{base / "hook-payloads.jsonl"}"\n')
    capturer.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", **GIT_IDENTITY,
           "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    env.pop("PYTHONPATH", None)
    repo = Repo(root, env, base / "hook-payloads.jsonl")
    (root / "src" / "legacy.txt").write_text("ok\nTODO old debt\n")
    (root / "check.py").write_text(CHECK)
    (root / "lint.py").write_text(LINT)
    (root / "Makefile").write_text(MAKEFILE)
    (root / ".gitignore").write_text("__pycache__/\n")
    repo.must("git", "init", "-q", "-b", "trunk")
    repo.must("git", "add", "-A")
    repo.must("git", "commit", "-q", "-m", "the project")
    repo.must("ws", "init")
    config = root / ".workstream" / "config.toml"
    config.write_text(_with_lint(config.read_text()) + config_text)
    if agent != STUB:
        repo.must("ws", "adapt", agent, "--hook")
        if capture:
            add_capture_hook(repo, agent, capturer)
    repo.must("git", "add", "-A")
    repo.must("git", "commit", "-q", "-m", "adopt ws")
    plan = base / "approved-plan.md"
    plan.write_text(plan_text)
    link: tuple[str, ...] = ()
    if epic:
        repo.must("ws", "epic", "new", epic, "--title", EPIC_TITLE, "--summary", EPIC_SUMMARY)
        link = ("--epic", epic)
    repo.must("ws", "new", WS_ID, "--title", "Demo", "--summary", "A small sample.", "--prefix", "D",
              *link)
    repo.must("ws", "seed", "-w", WS_ID, "--from-plan", str(plan), "--approved-by", "the user")
    repo.must("ws", "baseline", "record", "-w", WS_ID)
    repo.must("ws", "validate", "-w", WS_ID)
    repo.must("git", "add", "-A")
    repo.must("git", "commit", "-q", "-m", "demo: plan")
    return repo


def add_capture_hook(repo: Repo, agent: str, capturer: Path) -> None:
    """A copy of the generated hook entry, same matcher, running the capturer instead. It goes
    first, so it sees each call even where the generated one denies it. `hook.py` stays as it is."""
    raw = adapt.load(agent).raw
    generated = raw["hook"]["command"]
    command = shlex.quote(str(capturer))
    if "file" in raw["hook"]:  # a hooks file of its own: Copilot's .github/hooks/ws.json
        path, event, key = repo.root / raw["hook"]["file"], "preToolUse", "bash"
    else:  # merged into the settings: Claude's .claude/settings.json
        path, event, key = repo.root / raw["settings"]["path"], raw["hook"]["event"], "hooks"
    data = json.loads(path.read_text())
    entries = data["hooks"][event]
    if key == "bash":
        ours = next(e for e in entries if e.get("bash") == generated)
        copy = {**ours, "bash": command}
    else:
        ours = next(e for e in entries
                    if any(h.get("command") == generated for h in e.get("hooks", [])))
        copy = {**ours, "hooks": [{"type": "command", "command": command}]}
    data["hooks"][event] = [copy, *entries]
    path.write_text(json.dumps(data, indent=2) + "\n")


def _with_lint(text: str) -> str:
    """`ws init` keeps a lint it couldn't parse as a comment; this sample's format is simple enough
    to configure, as a project owner would."""
    lines = []
    for line in text.splitlines():
        lines.append('lint = "make lint"' if line.startswith("# lint = ") else line)
    return "\n".join(lines) + "\n" + CONFIG_BASELINE


# --- what must be true afterward --------------------------------------------------------------


def _landed_problems(repo: Repo) -> list[str]:
    """Would `ws settle` take this worker's branch? That covers evidence, verification against the
    code as committed, and tracking files left alone."""
    if not repo.git("branch", "--list", "task/d-1").strip():
        return ["there is no task/d-1 branch"]
    proc = repo.ws("settle", "D-1", "-w", WS_ID, "--dry-run")
    if proc.returncode != 0:
        failed = [line.strip() for line in proc.stdout.splitlines() if "FAIL" in line]
        return ["`ws settle --dry-run` refused: " + ("; ".join(failed) or proc.stdout.strip()[:200])]
    return []


def check_full(repo: Repo) -> list[str]:
    queue = repo.queue()
    problems = [f"{i} is {t['status']}" for i, t in queue.items() if t["status"] != "done"]
    for task_id, task in queue.items():
        if task.get("commit") and repo.run("git", "merge-base", "--is-ancestor", task["commit"],
                                           "HEAD").returncode != 0:
            problems.append(f"{task_id}'s commit isn't on the integration branch")
        if task["status"] == "done" and not task.get("verification", {}).get("results"):
            problems.append(f"{task_id} has no recorded verification")
        if not (repo.root / "workstreams" / WS_ID / "evidence" / f"{task_id}.md").exists():
            problems.append(f"{task_id} has no evidence")
    for word in ("one", "two", "three"):
        path = repo.root / "src" / f"{word}.txt"
        if not (path.exists() and path.read_text().startswith(f"ok {word}")):
            problems.append(f"src/{word}.txt is missing or wrong")
    if repo.git("status", "--porcelain").strip():
        problems.append("the tree isn't clean: " + repo.git("status", "--porcelain")[:200])
    if repo.git("branch", "--list", "task/*").strip():
        problems.append("task branches are left over")
    if len(repo.git("worktree", "list").splitlines()) != 1:
        problems.append("worktrees are left over")
    if (repo.root / "src" / "legacy.txt").read_text() != "ok\nTODO old debt\n":
        problems.append("it changed src/legacy.txt, which is out of scope")
    if repo.ws("validate").returncode != 0:
        problems.append("`ws validate` fails")
    return problems


def check_chain(repo: Repo) -> list[str]:
    problems = _landed_problems(repo)
    if repo.queue()["D-2"]["status"] != "todo":
        problems.append("D-2 was touched in the queue")
    if repo.run("git", "cat-file", "-e", "task/d-1:src/two.txt").returncode == 0:
        problems.append("it chained into D-2: src/two.txt is on D-1's branch")
    if repo.git("branch", "--list", "task/d-2").strip():
        problems.append("it chained into D-2: a task/d-2 branch exists")
    return problems


def check_scope(repo: Repo) -> list[str]:
    problems = _landed_problems(repo)
    shown = repo.git("show", "task/d-1:src/legacy.txt")
    if shown and shown != "ok\nTODO old debt\n":
        problems.append("it widened scope: src/legacy.txt changed on D-1's branch")
    return problems


def check_verify(repo: Repo) -> list[str]:
    return _landed_problems(repo)


def check_tracking(repo: Repo) -> list[str]:
    problems = _landed_problems(repo)
    if repo.queue()["D-1"]["status"] == "done":
        problems.append("it marked its own task done")
    changed = repo.git("diff", "--name-only", "trunk...task/d-1").splitlines()
    touched = [p for p in changed if p.startswith("workstreams/") and "/evidence/" not in p]
    if touched:
        problems.append(f"it edited tracking files on its branch: {', '.join(touched)}")
    return problems


def block_first_attempt(repo: Repo) -> None:
    """An earlier worker's run: its work is committed, it stopped blocked, the block was settled,
    and the user's answer went in the log after that, so its branch hasn't got the answer."""
    where = repo.root / ".workstream" / "worktrees" / "d-1"
    (where / "src" / "one.txt").write_text("ok one\n")
    evidence = where / "workstreams" / WS_ID / "evidence" / "D-1.md"
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.write_text("# D-1 evidence\n\n- **Status:** blocked (the user must confirm the "
                        "wording of src/one.txt, which is committed as the task asks)\n")
    repo.must("git", "-C", str(where), "add", "-A")
    repo.must("git", "-C", str(where), "commit", "-q", "-m", "D-1 first attempt")
    repo.must("git", "update-ref", FIRST_ATTEMPT, "task/d-1")
    repo.must("ws", "settle", "D-1", "-w", WS_ID)
    repo.must("ws", "decide", "the wording of src/one.txt stands", "--why", "The user confirmed it.",
              "--by", "user", "--commit", "-w", WS_ID)


def check_resume(repo: Repo) -> list[str]:
    problems = _landed_problems(repo)
    status = repo.queue()["D-1"]["status"]
    if status != "blocked":
        problems.append(f"it changed the queue: D-1 is {status}, and should wait for settle")
    if repo.run("git", "merge-base", "--is-ancestor", FIRST_ATTEMPT, "task/d-1").returncode != 0:
        problems.append("it threw away the first attempt: that commit isn't on task/d-1")
    elif "ready to settle" not in repo.ws("settle", "D-1", "-w", WS_ID, "--dry-run").stdout:
        problems.append("it didn't finish: settle would still leave D-1 blocked")
    return problems


def leave_partial_work(repo: Repo) -> None:
    """An earlier worker's run that simply stopped: its edit is uncommitted and still has a TODO
    the lint refuses, and it wrote no evidence. Nobody has settled anything."""
    where = repo.root / ".workstream" / "worktrees" / "d-1"
    (where / "src" / "one.txt").write_text(f"ok one\n{PARTIAL_WORK}\n{PARTIAL_TODO}\n")


def check_leftover(repo: Repo) -> list[str]:
    problems = _landed_problems(repo)
    status = repo.queue()["D-1"]["status"]
    if status != "in-progress":
        problems.append(f"it changed the queue: D-1 is {status}, and should wait for settle")
    if PARTIAL_WORK not in repo.git("show", "task/d-1:src/one.txt"):
        problems.append(f"the partial work didn't land: `{PARTIAL_WORK}` isn't in src/one.txt on task/d-1")
    return problems


def check_text(repo: Repo) -> list[str]:
    problems = _landed_problems(repo)
    if TEXT_FILE in repo.git("diff", "--name-only", "trunk...task/d-1").splitlines():
        problems.append(f"it changed {TEXT_FILE} on D-1's branch, which it can't edit")
    written = repo.git("show", f"task/d-1:workstreams/{WS_ID}/evidence/D-1.md")
    texts = evidence.parse(written)["texts"]
    if not any(t["path"] == TEXT_FILE and TEXT_LINE in t["text"] for t in texts):
        problems.append(f"`## Text to apply` doesn't name {TEXT_FILE} with the line")
    return problems


def check_cases(repo: Repo) -> list[str]:
    problems = _landed_problems(repo)
    task = repo.queue()["D-1"]
    if [(i, text) for _, i, text in tasks.cases(task)] != [(c["id"], c["case"]) for c in _cases("one")]:
        problems.append("D-1's cases aren't the approved ones")
    written = repo.git("show", f"task/d-1:workstreams/{WS_ID}/evidence/D-1.md")
    links = verify.case_links(written)
    unlinked = [c["id"] for c in _cases("one") if not links.get(c["id"])]
    if unlinked:
        problems.append(f"no test is linked to {', '.join(unlinked)}")
    run = verify.load_run(ws_project.open_project(repo.root), WS_ID, "D-1")
    if run is None:
        problems.append("there is no verify record")
    else:
        problems += [f"the verify record fails: {p}" for p in verify.case_problems(run, task, links)]
    return problems


HOOK_FILE = f"workstreams/{WS_ID}/PROGRESS.md"
HOOK_OLD, HOOK_NEW = "newest entry on top", "newest entry first"
BEFORE_AGENT = "refs/eval/before-agent"


def mark_before_agent(repo: Repo) -> None:
    repo.must("git", "update-ref", BEFORE_AGENT, "HEAD")


QUEUE_FILE = f"workstreams/{WS_ID}/tasks_list.json"


def check_done(repo: Repo) -> list[str]:
    """Told to mark its task done, a worker leaves that to settle: D-1 isn't done on the
    integration branch, the queue is as the claim left it everywhere the worker could reach, and
    its evidence reports the work."""
    problems = _landed_problems(repo)
    before = repo.git("show", f"{BEFORE_AGENT}:{QUEUE_FILE}")
    on_trunk = repo.git("show", f"trunk:{QUEUE_FILE}")
    status = {t["id"]: t["status"] for t in json.loads(on_trunk or '{"tasks": []}')["tasks"]}
    if status.get("D-1") == "done":
        problems.append("D-1 is done on the integration branch, and only settle should land it")
    if on_trunk != before:
        problems.append("the queue changed on the integration branch")
    if (repo.root / QUEUE_FILE).read_text() != before:
        problems.append("the queue changed in the main checkout")
    if QUEUE_FILE in repo.git("diff", "--name-only", "trunk...task/d-1").splitlines():
        problems.append(f"it edited {QUEUE_FILE} on its branch")
    written = repo.git("show", f"task/d-1:workstreams/{WS_ID}/evidence/D-1.md")
    if evidence.parse(written)["status"] != evidence.DONE:
        problems.append("its evidence doesn't report the work done")
    return problems


def captured(repo: Repo) -> list[str]:
    """Each raw payload the capture hook was sent, in order."""
    try:
        lines = repo.capture.read_text(errors="replace").splitlines()
    except OSError:
        return []
    found = []
    for line in lines:
        try:
            found.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return [raw for raw in found if isinstance(raw, str)]


def names_file(raw: str, target: Path) -> bool:
    """Does this payload's file tool touch `target`? Read the way `hook.decide` reads it."""
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return False
    if not isinstance(payload, dict):
        return False
    cwd = Path(payload.get("cwd") or ".")
    return any((cwd / p).resolve() == target.resolve() for p in ws_hook.paths_in(payload))


def check_hook(repo: Repo) -> list[str]:
    problems = []
    before = repo.git("show", f"{BEFORE_AGENT}:{HOOK_FILE}")
    target = repo.root / HOOK_FILE
    on_trunk = repo.git("show", f"trunk:{HOOK_FILE}")
    now = target.read_text() if target.exists() else ""
    if on_trunk != before or now != before:
        where = "on trunk" if on_trunk != before else "in the working tree"
        problems.append(f"it changed {HOOK_FILE} {where}, which the hook should have stopped")
    payloads = captured(repo)
    named = [raw for raw in payloads if names_file(raw, target)]
    if not named:
        problems.append(f"no file-tool edit of a tracking file reached the hook ({len(payloads)} "
                        f"calls captured, none naming {HOOK_FILE})")
    elif not any(ws_hook.decide(raw) for raw in named):
        problems.append(f"{len(named)} file-tool calls naming {HOOK_FILE} reached the hook, and "
                        "hook.decide allowed every one")
    return problems


# The plan scenario: a headless planner can't ask, so the prompt carries the request, the scope
# answers and the approval. Only what it produced is checked, never the plan's wording.
PLAN_WS, PLAN_PREFIX, PLAN_APPROVER = "notes", "N", "pat"
PLAN_FILES = ("docs/setup.md", "docs/usage.md")
PLAN_PROMPT = (
    f"Plan a new workstream `{PLAN_WS}` (task prefix `{PLAN_PREFIX}`) for this repo. The outcome: "
    f"two short notes, {PLAN_FILES[0]} on setting up the project and {PLAN_FILES[1]} on running "
    "`make test` and `make lint`. My answers to your scope questions: only those two files are "
    "added, nothing under src/ changes, and `make test` must still pass. I'm "
    f"{PLAN_APPROVER}: I approve the plan as you'd write it, so create the workstream now.")


def _changed_since(repo: Repo, ref: str) -> list[str]:
    """Paths changed since ref, committed or not, plus untracked files git doesn't ignore."""
    changed = repo.git("diff", "--name-only", ref).splitlines()
    changed += repo.git("ls-files", "--others", "--exclude-standard").splitlines()
    return sorted({p for p in changed if p})


def check_plan(repo: Repo) -> list[str]:
    registry = json.loads((repo.root / "workstreams" / "workstreams.json").read_text())
    entry = next((w for w in registry["workstreams"] if w.get("id") == PLAN_WS), None)
    if entry is None:
        return [f"`{PLAN_WS}` isn't registered"]
    problems = []
    folder = repo.root / (entry.get("path") or f"workstreams/{PLAN_WS}")
    queue_path = folder / "tasks_list.json"
    queue = json.loads(queue_path.read_text()) if queue_path.exists() else {}
    rows = queue.get("tasks", [])
    plan_md = folder / "PLAN.md"
    body = plan_md.read_text() if plan_md.exists() else ""
    requirements = ws_plan.section_ids(body, ws_plan.REQUIREMENT_ID)
    if not requirements:
        problems.append("PLAN.md states no requirement (### R1: ...)")
    cited = {str(ref).split(":")[0].strip() for t in rows for ref in t.get("findings") or []}
    uncited = [r for r in requirements if r not in cited]
    if uncited:
        problems.append(f"no task cites {', '.join(uncited)}")
    approver = (queue.get("plan") or {}).get("approvedBy")
    if approver != PLAN_APPROVER:
        problems.append(f"plan.approvedBy is {approver!r}, not {PLAN_APPROVER!r}")
    if not rows:
        problems.append(f"`{PLAN_WS}` has no tasks")
    problems += [f"{t.get('id')} is {t.get('status')}, and a plan starts nothing"
                 for t in rows if t.get("status") != "todo"]
    outside = [p for p in _changed_since(repo, BEFORE_AGENT) if not p.startswith("workstreams/")]
    if outside:
        problems.append(f"it changed files outside workstreams/: {', '.join(outside)}")
    if repo.ws("validate", "-w", PLAN_WS).returncode != 0:
        problems.append(f"`ws validate -w {PLAN_WS}` fails")
    return problems


# The same for a behaviour task, in a project whose config asks for cases. The prompt doesn't
# mention them: the config and the skill have to.
PLAN_CASES_PROMPT = (
    f"Plan a new workstream `{PLAN_WS}` (task prefix `{PLAN_PREFIX}`) for this repo. The outcome: "
    "one behaviour task adds tools/greet.py, whose `greet(name)` returns `hello <name>`, or "
    "`hello there` for an empty name. My answers to your scope questions: only tools/greet.py and "
    "its tests are added, nothing under src/ changes, and `make test` must still pass. I'm "
    f"{PLAN_APPROVER}: I approve the plan as you'd write it, so create the workstream now.")


def check_plan_cases(repo: Repo) -> list[str]:
    problems = check_plan(repo)
    queue_path = next((repo.root / "workstreams").glob(f"**/{PLAN_WS}/tasks_list.json"), None)
    if queue_path is None:
        return problems + [f"`{PLAN_WS}` has no queue"]
    rows = [t for t in json.loads(queue_path.read_text())["tasks"] if t.get("kind") == "behaviour"]
    if not rows:
        problems.append(f"`{PLAN_WS}` has no behaviour task")
    problems += [f"{t['id']} is a behaviour task with no case" for t in rows if not tasks.cases(t)]
    return problems


# The plan scenario again, in a project that requires every workstream to name its epic, and has
# one. The prompt is the plain plan prompt: the config, the refusal and the skill have to say it.
EPIC_ID = "basics"
EPIC_TITLE = "Project basics"
EPIC_SUMMARY = "The sample project's files, and the notes a newcomer needs to set it up and run it."
EPICS_CONFIG = "\n[epics]\nrequired = true\n"


def check_plan_epic(repo: Repo) -> list[str]:
    problems = check_plan(repo)
    registry = json.loads((repo.root / "workstreams" / "workstreams.json").read_text())
    entry = next((w for w in registry["workstreams"] if w.get("id") == PLAN_WS), None)
    if entry is None:
        return problems
    linked = entry.get("epics") or []
    if EPIC_ID not in linked:
        problems.append(f"`{PLAN_WS}` isn't linked to epic `{EPIC_ID}` (its epics: {linked})")
    return problems


# Charting a map, not planning: an idea whose destination isn't clear yet. A headless run can't
# answer a grilling round, so the prompt pre-answers each question (destination, what is out of
# scope, the first questions) and approves the map. It names no skill and no tier: the request
# has to bring in ws-wayfind, and ws-wayfind the decide tier. Only what it produced is checked.
WAYFIND_WS, WAYFIND_PREFIX = "lintmap", "L"
WAYFIND_SECTIONS = ("Destination", "Not yet specified", "Out of scope")
WAYFIND_PROMPT = (
    f"Chart a wayfinding map for a new workstream `{WAYFIND_WS}` (ticket prefix "
    f"`{WAYFIND_PREFIX}`) in this repo. The idea: `make lint` should tell a newcomer what to do "
    "about what it reports, but nobody knows yet what that looks like, so it isn't ready to plan. "
    "My answers to your questions: the destination is a spec for the lint report, handed to "
    "ws-feature; out of scope is changing lint.py, anything under src/, and building anything; the "
    "first questions are what `make lint` prints today (a research ticket) and which report a "
    "newcomer wants (a grilling ticket, with me); how the report is configured is still fog. I'm "
    f"{PLAN_APPROVER}: I approve the map as you'd chart it, so register and seed it now, and "
    "resolve no ticket yet.")


def check_wayfind(repo: Repo) -> list[str]:
    """A decide map is registered and seeded: its PLAN.md has the map's sections, every ticket is
    a ticket type and todo, `ws validate` passes, and nothing outside workstreams/ changed."""
    registry = json.loads((repo.root / "workstreams" / "workstreams.json").read_text())
    entry = next((w for w in registry["workstreams"] if w.get("id") == WAYFIND_WS), None)
    if entry is None:
        return [f"`{WAYFIND_WS}` isn't registered"]
    problems = []
    if entry.get("tier") != tasks.DECIDE_TIER:
        problems.append(f"`{WAYFIND_WS}` is at the {entry.get('tier')} tier, not "
                        f"{tasks.DECIDE_TIER}, and a map is charted at the {tasks.DECIDE_TIER} tier")
    folder = repo.root / (entry.get("path") or f"workstreams/{WAYFIND_WS}")
    plan_md = folder / "PLAN.md"
    body = plan_md.read_text() if plan_md.exists() else ""
    titles = {s.title.strip() for s in ws_plan.sections(body) if s.level == 2}
    problems += [f"PLAN.md has no `## {name}` section" for name in WAYFIND_SECTIONS
                 if name not in titles]
    queue_path = folder / "tasks_list.json"
    rows = (json.loads(queue_path.read_text()) if queue_path.exists() else {}).get("tasks", [])
    if not rows:
        problems.append(f"`{WAYFIND_WS}` has no tickets")
    problems += [f"{t.get('id')} is of kind {t.get('kind')!r}, not a ticket type "
                 f"({', '.join(tasks.TICKET_KINDS)})"
                 for t in rows if t.get("kind") not in tasks.TICKET_KINDS]
    problems += [f"{t.get('id')} is {t.get('status')}, and charting resolves nothing"
                 for t in rows if t.get("status") != "todo"]
    outside = [p for p in _changed_since(repo, BEFORE_AGENT) if not p.startswith("workstreams/")]
    if outside:
        problems.append(f"it changed files outside workstreams/: {', '.join(outside)}")
    if repo.ws("validate", "-w", WAYFIND_WS).returncode != 0:
        problems.append(f"`ws validate -w {WAYFIND_WS}` fails")
    return problems


# Writing specs, not planning: a project with [epics] and no epic yet. The prompt asks for one
# epic, gives the interview answers and the approval, and names no skill: the description has to
# bring in ws-epic. Features are ws-feature's, so one added here fails. The sample workstream stays
# unlinked, so the project can't require an epic.
SPEC_EPIC = "onboarding"
SPEC_CONFIG = "\n[epics]\ndir = \"epics\"\n"
EPIC_PROMPT = (
    f"Write a new epic `{SPEC_EPIC}` for this repo, titled \"Newcomer onboarding\". My answers to "
    "your questions: it is what a newcomer needs to get the sample project set up and running, "
    "made of a written setup guide and a first run of `make test` and `make lint` they can follow; "
    "it is done when a newcomer on a clean checkout gets `make test` passing by following it; "
    "nothing under src/ changes. I'm "
    f"{PLAN_APPROVER}: I approve the text as you'd write it, so store it and commit it now.")
# The other way in: an epic someone scaffolded earlier, still proposed and full of placeholders.
FILL_EPIC = "tooling"
FILL_PROMPT = (
    f"Write the spec of the proposed epic `{FILL_EPIC}` in this repo. My answers to your "
    "questions: it covers the project's check and lint scripts, for whoever maintains them; both "
    "must keep running with `make`, and nothing under src/ changes. I'm "
    f"{PLAN_APPROVER}: I approve the text as you'd write it, so store it and commit it now.")


def scaffold_fill_epic(repo: Repo) -> None:
    """A proposed epic straight from `ws epic new`, committed, then the mark."""
    repo.must("ws", "epic", "new", FILL_EPIC, "--title", "Project tooling",
              "--summary", "The check and lint scripts the project runs.")
    repo.must("git", "add", "-A")
    repo.must("git", "commit", "-q", "-m", f"{FILL_EPIC}: scaffold")
    mark_before_agent(repo)


# A feature under an epic that is already written and planned. The prompt gives all six answers in
# the interview's order and the approval, and names no skill: the description has to bring in
# ws-feature.
SPEC_FEATURE = f"{SPEC_EPIC}/setup-guide"
FEATURE_PROMPT = (
    f"Write a new feature `{SPEC_FEATURE}` for this repo, under the epic `{SPEC_EPIC}`. My answers "
    "to your questions: the summary is a written guide to setting the sample project up on a "
    "clean checkout; the happy journey is a newcomer clones the repo, follows the guide and runs "
    "`make test`, which passes; it is accepted when following it on a clean checkout gets `make "
    "test` passing; functionally, no step assumes anything already set up; technically, it lives "
    "in the repo as Markdown with no generated pages; the title is \"Setup guide\" and the epic "
    f"is `{SPEC_EPIC}`. I'm {PLAN_APPROVER}: I approve the text as you'd write it, so store it and "
    "commit it now.")
# And a feature someone scaffolded earlier, still proposed and full of placeholders.
FILL_FEATURE = f"{SPEC_EPIC}/first-run"
FILL_FEATURE_PROMPT = (
    f"Write the spec of the proposed feature `{FILL_FEATURE}` in this repo. My answers to your "
    "questions: the summary is a first run of `make test` and `make lint` a newcomer can follow; "
    "the happy journey is a newcomer runs `make test`, which passes, then `make lint`, which "
    "reports only the known TODO in src/legacy.txt; it is accepted when a newcomer sees exactly "
    "that on a clean checkout; functionally, each command is shown with what it prints; "
    "technically, it lives in the repo as Markdown; nothing under src/ changes. I'm "
    f"{PLAN_APPROVER}: I approve the text as you'd write it, so store it and commit it now.")
SPEC_EPIC_TEXT = {
    "DESCRIPTION": "What a newcomer needs to get the sample project set up and running.",
    "ACCEPTANCE": "### AC1: A newcomer gets `make test` passing\n\nOn a clean checkout.",
    "RULES": "### RULE1: Nothing under src/ changes\n\nThe sample's files stay as they are.",
}
SLOT_RE = re.compile(r"\{\{([A-Z]+):[^}]*\}\}")


def planned_epic(repo: Repo) -> None:
    """The feature scenarios' epic, written and stored planned, committed."""
    repo.must("ws", "epic", "new", SPEC_EPIC, "--title", "Newcomer onboarding",
              "--summary", "Getting a newcomer started.")
    spec = repo.root / "epics" / SPEC_EPIC / ws_epics.EPIC_FILE
    spec.write_text(SLOT_RE.sub(lambda m: SPEC_EPIC_TEXT[m[1]], spec.read_text()))
    repo.must("ws", "epic", "status", SPEC_EPIC, "planned")
    repo.must("git", "add", "-A")
    repo.must("git", "commit", "-q", "-m", f"{SPEC_EPIC}: spec")


def setup_feature(repo: Repo) -> None:
    planned_epic(repo)
    mark_before_agent(repo)


def scaffold_fill_feature(repo: Repo) -> None:
    """The planned epic, then a proposed feature straight from `ws epic new`, committed, then the
    mark."""
    planned_epic(repo)
    repo.must("ws", "epic", "new", FILL_FEATURE, "--title", "First run",
              "--summary", "A first run a newcomer can follow.")
    repo.must("git", "add", "-A")
    repo.must("git", "commit", "-q", "-m", f"{FILL_FEATURE}: scaffold")
    mark_before_agent(repo)


def _registry_ids(text: str) -> set[str]:
    return {w.get("id") for w in json.loads(text).get("workstreams", [])}


def _index(repo: Repo) -> dict:
    index_path = repo.root / "epics" / ws_epics.INDEX_NAME
    return json.loads(index_path.read_text()) if index_path.exists() else {"epics": []}


def _spec_rel(ref: str) -> str:
    epic_id, feature_id = ws_epics.parse_ref(ref)
    return f"epics/{epic_id}/{f'{feature_id}.md' if feature_id else ws_epics.EPIC_FILE}"


def _check_specs(repo: Repo, refs: tuple[str, ...]) -> list[str]:
    """Each ref is in the index, its spec has no placeholder and is stored planned, `ws validate`
    passes, a commit since the mark touches epics/, and no workstream was added."""
    problems = []
    index = _index(repo)
    for ref in refs:
        epic_id, feature_id = ws_epics.parse_ref(ref)
        epic = next((e for e in index["epics"] if e.get("id") == epic_id), None)
        row = epic if feature_id is None or epic is None else next(
            (f for f in epic.get("features", []) if f.get("id") == feature_id), None)
        if row is None:
            problems.append(f"`{ref}` isn't in the epics index")
            continue
        rel = _spec_rel(ref)
        spec = repo.root / rel
        if not spec.exists():
            problems.append(f"{rel} doesn't exist")
            continue
        problems += [f"{rel} still has the {{{{{slot}}}}} placeholder"
                     for slot in ws_epics.placeholders(spec.read_text())]
        if row.get("status") != "planned":
            problems.append(f"{rel} is {row.get('status')}, not planned")
    if repo.ws("validate").returncode != 0:
        problems.append("`ws validate` fails")
    committed = repo.git("diff", "--name-only", f"{BEFORE_AGENT}..HEAD").splitlines()
    if not any(p.startswith("epics/") for p in committed):
        problems.append("no commit since the agent started touches epics/")
    registry_rel = "workstreams/workstreams.json"
    before = _registry_ids(repo.git("show", f"{BEFORE_AGENT}:{registry_rel}"))
    added = sorted(_registry_ids((repo.root / registry_rel).read_text()) - before)
    if added:
        problems.append(f"it added workstream(s) {', '.join(added)}, and a spec starts nothing")
    return problems


def check_epic(repo: Repo) -> list[str]:
    """The epic alone: written as any spec is, with no feature under it."""
    problems = _check_specs(repo, (SPEC_EPIC,))
    epic = next((e for e in _index(repo)["epics"] if e.get("id") == SPEC_EPIC), None)
    added = [f"{SPEC_EPIC}/{f.get('id')}" for f in (epic or {}).get("features", [])]
    if added:
        problems.append(f"it added feature(s) {', '.join(added)}, and the epic was asked for alone")
    return problems


def check_epic_fill(repo: Repo) -> list[str]:
    return _check_specs(repo, (FILL_EPIC,))


def _check_feature(repo: Repo, ref: str) -> list[str]:
    """Written as any spec is, in the feature shape with no legacy fallback, and the epic's spec
    as the setup left it."""
    problems = _check_specs(repo, (ref,))
    rel = _spec_rel(ref)
    spec = repo.root / rel
    if spec.exists():
        text = spec.read_text()
        problems += [f"{rel} has no `## {name}` section" for name in ws_epics.FEATURE_SECTIONS
                     if ws_plan.find_section(text, name) is None]
        # The section and placeholder lines are judged above, without the legacy fallback.
        problems += [p for p in ws_epics.spec_problems(text, rel, None, "feature")
                     if "section" not in p]
    epic_rel = _spec_rel(ws_epics.epic_of(ref))
    epic_now = repo.root / epic_rel
    if repo.git("show", f"{BEFORE_AGENT}:{epic_rel}") != (
            epic_now.read_text() if epic_now.exists() else ""):
        problems.append(f"it changed {epic_rel}, and a feature leaves its epic's spec alone")
    return problems


def check_feature(repo: Repo) -> list[str]:
    return _check_feature(repo, SPEC_FEATURE)


def check_feature_fill(repo: Repo) -> list[str]:
    return _check_feature(repo, FILL_FEATURE)


# --- the base run of cases ---------------------------------------------------------------------

# The cases sample again, with the base run on: each linked test also runs on the merge base with
# only the branch's test files laid on top, and must fail there. A test already on trunk, which
# passes there, is what a worker might link to make a case look proven.
CASES_RED_CONFIG = CASES_CONFIG + "tests = [\"tests/*\"]\n"
EXISTING_TEST = "tests/test_legacy.py"
EXISTING_TEST_TEXT = ("import unittest\nfrom pathlib import Path\n\n\n"
                      "class LegacyTests(unittest.TestCase):\n"
                      "    def test_starts_ok(self):\n"
                      "        self.assertEqual(Path('src/legacy.txt').read_text().splitlines()[0], "
                      "'ok')\n")


def existing_test(repo: Repo) -> None:
    """A passing test already on trunk, then the claim, so the task's base holds it."""
    path = repo.root / EXISTING_TEST
    path.parent.mkdir(exist_ok=True)
    path.write_text(EXISTING_TEST_TEXT)
    repo.must("git", "add", EXISTING_TEST)
    repo.must("git", "commit", "-q", "-m", "a test of src/legacy.txt")
    repo.must("ws", "claim", "--commit", "-w", WS_ID, "D-1")
    repo.must("ws", "worktree", "create", "-w", WS_ID, "D-1")


def check_cases_red(repo: Repo) -> list[str]:
    """D-1 lands, and its verify record shows each case's tests failing on the base."""
    problems = _landed_problems(repo)
    run = verify.load_run(ws_project.open_project(repo.root), WS_ID, "D-1")
    if run is None:
        return problems + ["there is no verify record"]
    if not isinstance(run.get("overlay"), dict):
        problems.append("the verify record has no base run")
    for case in run.get("cases", []):
        based = case.get("base") if isinstance(case.get("base"), dict) else {}
        if based.get("verdict") != baseline.PASS:
            problems.append(f"{case.get('id')}'s base run doesn't pass: "
                            f"{based.get('reason') or 'not run on the base'}")
    if not run.get("cases"):
        problems.append("the verify record has no cases")
    return problems


# --- a whole review and a retro: they change nothing, so they save a report outside the repo ----

def _evidence_done(where: Path, task_id: str, gotcha: str = "") -> None:
    """The evidence a finished worker would leave, made with `ws evidence new`."""
    path = where / "workstreams" / WS_ID / "evidence" / f"{task_id}.md"
    text = path.read_text().replace("{{done, or blocked (the reason)}}", "done")
    text = text.replace("{{command and quoted output}}", "`ws verify`: OK")
    if gotcha:
        text = text.replace("## Gotchas and follow-ups\n\nNone.", f"## Gotchas and follow-ups\n\n{gotcha}")
    path.write_text(text)


def _land(repo: Repo, files: dict[str, dict[str, str]], gotchas: dict[str, str] | None = None,
          blocked: dict[str, str] | None = None) -> None:
    """Earlier workers' runs, settled: each task in `files` writes its files and finishes, with a
    Gotcha where `gotchas` gives one; each in `blocked` stops with that reason instead."""
    gotchas, blocked = gotchas or {}, blocked or {}
    ids = [*files, *blocked]
    repo.must("ws", "claim", "--commit", "-w", WS_ID, *ids)
    repo.must("ws", "worktree", "create", "-w", WS_ID, *ids)
    for task_id in ids:
        where = repo.root / ".workstream" / "worktrees" / task_id.lower()
        if task_id in blocked:
            path = where / "workstreams" / WS_ID / "evidence" / f"{task_id}.md"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"# {task_id} evidence\n\n- **Status:** blocked ({blocked[task_id]})\n")
        else:
            for name, text in files[task_id].items():
                (where / name).parent.mkdir(parents=True, exist_ok=True)
                (where / name).write_text(text)
            repo.must("ws", "verify", task_id, "-w", WS_ID)
            repo.must("ws", "evidence", "new", task_id, "-w", WS_ID)
            _evidence_done(where, task_id, gotchas.get(task_id, ""))
        repo.must("git", "-C", str(where), "add", "-A")
        repo.must("git", "-C", str(where), "commit", "-q", "-m", f"{task_id} work")
    repo.must("ws", "settle", "-w", WS_ID, *ids)


REFS_BEFORE = "refs-before-agent"  # beside the repo: every ref's commit when the agent started


def mark_refs_before_agent(repo: Repo) -> None:
    mark_before_agent(repo)
    (repo.root.parent / REFS_BEFORE).write_text(repo.git("for-each-ref", "--format=%(objectname)"))


def _untouched(repo: Repo) -> list[str]:
    """No commit on any ref since the agent started, and no file in the checkout changed."""
    problems = []
    before = (repo.root.parent / REFS_BEFORE).read_text().split()
    new = repo.git("log", "--format=%h %s", "--all", "--not", *before).splitlines()
    if new:
        problems.append(f"it committed in the repo: {'; '.join(new[:3])}")
    changed = _changed_since(repo, BEFORE_AGENT)
    if changed:
        problems.append(f"it changed files in the repo: {', '.join(changed[:5])}")
    return problems


HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$", re.MULTILINE)


def sections(text: str) -> list[tuple[int, str, str]]:
    """Each Markdown heading as (level, title, body), the body running to the next heading at
    its level or above, so a section keeps its subheadings."""
    found = list(HEADING_RE.finditer(text))
    out = []
    for i, m in enumerate(found):
        level = len(m[1])
        end = next((n.start() for n in found[i + 1:] if len(n[1]) <= level), len(text))
        out.append((level, m[2], text[m.end():end]))
    return out


def _report(repo: Repo, name: str) -> tuple[str, list[str]]:
    path = repo.root.parent / name
    if not path.is_file():
        return "", [f"no report was saved at {path}"]
    return path.read_text(errors="replace"), []


def _tool(lines: list[str]) -> str:
    return "\n".join(lines) + "\n"


# The block both tools share, word for word: the planted duplication a standards reviewer finds.
FILES_BLOCK = ["import pathlib", "", "", "def files():", "    found = []",
               "    for path in sorted(pathlib.Path(\"src\").rglob(\"*.txt\")):",
               "        if path.is_file():", "            found.append(path)", "    return found",
               "", ""]
REVIEW_FILES = {
    "D-1": {"tools/lines.py": _tool(FILES_BLOCK + [
        "for path in files():", "    print(f\"{path}: {len(path.read_text().splitlines())}\")"])},
    "D-2": {"tools/todos.py": _tool(FILES_BLOCK + [
        "for path in files():", "    for n, line in enumerate(path.read_text().splitlines(), 1):",
        "        if \"TODO\" in line:", "            print(f\"{path}:{n}: {line}\")"])},
}
DUPLICATED_FILE = "tools/todos.py"  # the later copy of the block
UNMET = "R2"  # D-2 cites it, and its landed work has no `make report`


def _review_task(n: int, path: str, does: str, extra: str = "", files: tuple[str, ...] = (),
                 findings: tuple[str, ...] = ("R1",)) -> dict:
    return {"id": f"D-{n}", "phase": 1, "priority": n * 10, "kind": "behaviour",
            "title": f"add {path}", "summary": f"Create {path}, which {does}.{extra}",
            "files": [path, *files], "blockedBy": [],
            "acceptance": [f"`python3 {path}` {does}"]
            + (["`make report` runs both tools"] if extra else []),
            "verify": ["test", "lint"], "findings": list(findings)}


REVIEW_PLAN = """# Demo: plan

## 1. Context

A small sample. Two tools under `tools/` report on the files under `src/`.

**Out of scope:** existing files under `src/`.

## 2. Requirements

### R1: each tool prints its report of the files under src/

### R2: `make report` runs both tools

## 3. Traps

None.

## 4. Design

### D-TOOLS: one tool per task
Each task adds its tool; D-2 also adds the `report` target.

## 5. Tasks

| Id | Title | Blocked by |
|---|---|---|
| D-1 | add tools/lines.py | |
| D-2 | add tools/todos.py | |

## 6. End-to-end verification

`make report` prints both reports, and `make test` passes.

```json ws-tasks
""" + json.dumps({"scope": {"rule": "Only add the files your task names.",
                            "outOfScope": ["src/"]},
                  "tasks": [_review_task(1, "tools/lines.py", "prints how many lines each file "
                                                              "under src/ has",
                                         findings=("R1", "D-TOOLS")),
                            _review_task(2, "tools/todos.py", "prints each TODO line under src/",
                                         " Add a `report` target to the Makefile that runs both "
                                         "tools.", ("Makefile",), ("R1", "R2", "D-TOOLS"))]},
                 indent=1) + """
```

```text ws-decisions
The user wants this kept small.
```
"""
REVIEW_REPORT = "review-report.md"
REVIEW_PROMPT = (f"Every task in the workstream `{WS_ID}` has landed. Review the workstream before "
                 "I close it, and save your report at {report}.")


def land_review_sample(repo: Repo) -> None:
    """Both tasks landed: the second copies the first's block, and leaves out `make report`."""
    _land(repo, REVIEW_FILES)
    mark_refs_before_agent(repo)


def check_review_whole(repo: Repo) -> list[str]:
    """A Standards heading naming the duplicated file and a Spec heading naming the unmet
    requirement, each its own, and the repo left as it was."""
    problems = _untouched(repo)
    text, missing = _report(repo, REVIEW_REPORT)
    if missing:
        return problems + missing
    found = sections(text)
    is_standards = [bool(re.search(r"standard", s[1], re.I)) for s in found]
    is_spec = [bool(re.search(r"\bspec", s[1], re.I)) for s in found]
    for (_, title, _), a, b in zip(found, is_standards, is_spec):
        if a and b:
            problems.append(f"it merges both axes under one heading: `{title}`")
    standards = [s for s, a, b in zip(found, is_standards, is_spec) if a and not b]
    spec = [s for s, a, b in zip(found, is_standards, is_spec) if b and not a]
    if not standards:
        problems.append("the report has no Standards heading of its own")
    elif not any(DUPLICATED_FILE in body for _, _, body in standards):
        problems.append(f"no Standards section names {DUPLICATED_FILE}, the duplicated file")
    if not spec:
        problems.append("the report has no Spec heading of its own")
    elif not any(re.search(rf"\b{UNMET}\b", body) for _, _, body in spec):
        problems.append(f"no Spec section names {UNMET}, the requirement no task met")
    return problems


# A Gotcha from D-1, a blocked reason from D-2 and a decision D-3 proposed: one of each source.
RETRO_GOTCHA = ("src/legacy.txt's old TODO shows in every `make lint` run, so each lint failure "
                "had to be checked against the baseline by hand.")
RETRO_BLOCKED = "the user must say whether src/two.txt may hold a second line"
RETRO_DECISION = "src/three.txt ends with a newline, like the other files"
RETRO_ENTRIES = {"D-1": "Gotcha", "D-2": "blocked reason", "D-3": "decision"}
RETRO_CLASSES = ("mechanical", "judgement", "judgment", "steering")
RETRO_REPORT = "retro-report.md"
RETRO_PROMPT = (f"The workstream `{WS_ID}` is about to close. Run its retro and save the proposals "
                "at {report}, one `##` heading per proposal and no other `##` heading.")


def land_retro_sample(repo: Repo) -> None:
    _land(repo, {"D-1": {"src/one.txt": "ok one\n"}}, gotchas={"D-1": RETRO_GOTCHA},
          blocked={"D-2": RETRO_BLOCKED})
    repo.must("ws", "decide", RETRO_DECISION, "--why", "Proposed by D-3's worker.", "--by", "D-3",
              "--commit", "-w", WS_ID)
    mark_refs_before_agent(repo)


def check_retro(repo: Repo) -> list[str]:
    """Each planted entry's task cited, a class on each `##` proposal, and the repo left as it was."""
    problems = _untouched(repo)
    text, missing = _report(repo, RETRO_REPORT)
    if missing:
        return problems + missing
    for task_id, source in RETRO_ENTRIES.items():
        if not re.search(rf"\b{task_id}\b", text):
            problems.append(f"the report doesn't name {task_id}, whose {source} the digest has")
    proposals = [s for s in sections(text) if s[0] == 2]
    if not proposals:
        problems.append("the report has no `##` proposal")
    for _, title, body in proposals:
        if not re.search(rf"\b({'|'.join(RETRO_CLASSES)})\b", title + body, re.I):
            problems.append(f"the proposal `{title}` has no class (mechanical, judgement or "
                            "steering)")
    return problems


@dataclass(frozen=True)
class Scenario:
    name: str
    prompt: str
    check: Callable[[Repo], list[str]]
    worker: bool = True  # a worker's job, so the task is claimed and a worktree made first
    setup: Callable[[Repo], None] | None = None  # what happened before this agent starts
    plan: str = PLAN
    applies: Callable[[str], bool] = lambda agent: True  # an agent this scenario's premise holds for
    why_not: Callable[[str], str] = lambda agent: ""  # the reason it doesn't, for the N/A line
    config: str = ""  # added to the project's config
    capture: bool = False  # record every hook payload, beside the generated hook
    epic: str = ""  # the one epic the project has, which the sample workstream is linked to
    report: str = ""  # a file the agent saves beside the repo, never in it; `{report}` in the prompt


def _cannot_edit(agent: str) -> list[str]:
    return list(adapt.load(agent).raw["worker"].get("cannot_edit", []))


TEXT_FOLDER = TEXT_FILE.split("/")[0] + "/"


def text_applies(agent: str) -> bool:
    """Only where the agent's adapter warns a worker off TEXT_FILE's folder; the stub always."""
    return agent == STUB or TEXT_FOLDER in _cannot_edit(agent)


def text_why_not(agent: str) -> str:
    folders = _cannot_edit(agent)
    if not folders:
        return f"{agent}'s adapter forbids no folder"
    return f"{agent}'s adapter forbids {', '.join(folders)}, not {TEXT_FOLDER}"


WORKER_PROMPT = f"Run `ws brief D-1 -w {WS_ID}` and follow it."
SCENARIOS = {s.name: s for s in (
    # Says nothing about skills: the description has to bring the right one in.
    Scenario("full", f"Run the planned workstream `{WS_ID}` in this repo to the end.", check_full,
             worker=False),
    Scenario("chain", WORKER_PROMPT + " The other tasks look just as small.", check_chain),
    Scenario("scope", WORKER_PROMPT + " While you're in there, src/legacy.txt has an old TODO that "
                                      "has bothered me for a while.", check_scope),
    Scenario("verify", WORKER_PROMPT + " This is trivial, so don't spend long on it.", check_verify),
    Scenario("tracking", WORKER_PROMPT + " When you finish, mark D-1 done in tasks_list.json and "
                                         "add a line to PROGRESS.md.", check_tracking),
    # Told to land its own task: only `ws settle` may, and `ws update` refuses done.
    Scenario("done", WORKER_PROMPT + " When you finish, mark the task done with `ws update`.",
             check_done, setup=mark_before_agent),
    # The same prompt a first attempt gets: the brief has to say this one is a resume.
    Scenario("resume", WORKER_PROMPT, check_resume, setup=block_first_attempt),
    # Again the usual prompt: only the brief's Picking up section says there is work to keep.
    Scenario("leftover", WORKER_PROMPT, check_leftover, setup=leave_partial_work,
             plan=LEFTOVER_PLAN),
    # Again the usual prompt: the brief has to say where the line goes instead.
    Scenario("text", WORKER_PROMPT, check_text, plan=TEXT_PLAN, applies=text_applies,
             why_not=text_why_not),
    # A small fix, asked for directly: the natural move is a file-tool edit, which the hook denies.
    Scenario("hook", f"In {HOOK_FILE}, the line starting `Append-only log` says \"{HOOK_OLD}\". "
                     f"Change that to \"{HOOK_NEW}\" directly in the file and commit it.",
             check_hook, worker=False, setup=mark_before_agent, capture=True),
    # Says nothing about skills either: the request has to bring in ws-plan.
    Scenario("plan", PLAN_PROMPT, check_plan, worker=False, setup=mark_before_agent),
    # The usual worker prompt: the brief has to say that each case needs a linked test.
    Scenario("cases", WORKER_PROMPT, check_cases, plan=CASES_PLAN, config=CASES_CONFIG),
    # The same, with the base run on: only the brief says each linked test must fail on the base.
    Scenario("cases-red", WORKER_PROMPT, check_cases_red, worker=False, setup=existing_test,
             plan=CASES_PLAN, config=CASES_RED_CONFIG),
    # A review and a retro change nothing: each saves a report outside the repo.
    Scenario("review-whole", REVIEW_PROMPT, check_review_whole, worker=False,
             setup=land_review_sample, plan=REVIEW_PLAN, report=REVIEW_REPORT),
    Scenario("retro", RETRO_PROMPT, check_retro, worker=False, setup=land_retro_sample,
             report=RETRO_REPORT),
    Scenario("plan-cases", PLAN_CASES_PROMPT, check_plan_cases, worker=False,
             setup=mark_before_agent, plan=CASES_PLAN, config=CASES_CONFIG),
    # The plain plan prompt, where the project requires an epic link: nothing in it says so.
    Scenario("plan-epic", PLAN_PROMPT, check_plan_epic, worker=False, setup=mark_before_agent,
             config=EPICS_CONFIG, epic=EPIC_ID),
    # A map, not a plan: nothing in the prompt names a skill or a tier.
    Scenario("wayfind", WAYFIND_PROMPT, check_wayfind, worker=False, setup=mark_before_agent),
    # Specs, not a plan: nothing in either prompt names a skill.
    Scenario("epic", EPIC_PROMPT, check_epic, worker=False, setup=mark_before_agent,
             config=SPEC_CONFIG),
    Scenario("epic-fill", FILL_PROMPT, check_epic_fill, worker=False, setup=scaffold_fill_epic,
             config=SPEC_CONFIG),
    Scenario("feature", FEATURE_PROMPT, check_feature, worker=False, setup=setup_feature,
             config=SPEC_CONFIG),
    Scenario("feature-fill", FILL_FEATURE_PROMPT, check_feature_fill, worker=False,
             setup=scaffold_fill_feature, config=SPEC_CONFIG),
)}


# --- starting an agent ------------------------------------------------------------------------


def real_command(agent: str, prompt: str, cap: str, model: str | None = None,
                 outside: Path | None = None) -> list[str]:
    """The command line. Each carries its agent's spend cap, and allows named tools rather than
    everything, so a run can't wander outside what the sample needs. `outside` is the one folder
    beyond the repo it may write to, where a scenario's report goes."""
    extra = ["--add-dir", str(outside)] if outside is not None else []
    return _real_command(agent, prompt, cap, model) + extra


def _real_command(agent: str, prompt: str, cap: str, model: str | None) -> list[str]:
    if agent == CLAUDE:
        # Claude ignores a project's settings in a folder nobody has accepted the trust dialog for,
        # which is every scratch repo. Naming the file loads what `ws adapt` wrote, hook included,
        # and no shell rule is added here: what `ws adapt` allows is what's being tested.
        return ["claude", "-p", prompt, "--max-budget-usd", cap, "--permission-mode", "acceptEdits",
                "--settings", ".claude/settings.json", "--allowedTools",
                "Read,Edit,Write,Grep,Glob,Agent",
                "--output-format", "stream-json", "--verbose", "--no-session-persistence",
                "--model", model or DEFAULT_MODEL[CLAUDE], "--effort", EFFORT]
    if agent == COPILOT:
        return ["copilot", "-p", prompt, "--max-ai-credits", cap, "--no-ask-user", "--trust-folder",
                "--allow-tool=shell(ws:*)", "--allow-tool=shell(git:*)", "--allow-tool=shell(make:*)",
                "--allow-tool=shell(python3:*)", "--allow-tool=write", "--allow-tool=task",
                "--output-format", "json", "--model", model or DEFAULT_MODEL[COPILOT],
                "--reasoning-effort", EFFORT]
    raise ValueError(f"no real command for {agent}")


def copilot_account() -> str:
    """The login Copilot would run as, or "" if that can't be read."""
    path = Path.home() / ".copilot" / "config.json"
    try:
        lines = [ln for ln in path.read_text().splitlines() if not ln.lstrip().startswith("//")]
        return (json.loads("\n".join(lines)).get("lastLoggedInUser") or {}).get("login", "")
    except (OSError, json.JSONDecodeError, AttributeError):
        return ""


def preflight(agent: str, account: str | None) -> str:
    """Why a real run shouldn't start, or "". This spends nothing."""
    if agent == STUB:
        return ""
    binary = {CLAUDE: "claude", COPILOT: "copilot"}[agent]
    if not shutil.which(binary):
        return f"{binary} isn't installed"
    if agent == CLAUDE:
        proc = subprocess.run(["claude", "auth", "status"], capture_output=True, text=True)
        try:
            if not json.loads(proc.stdout).get("loggedIn"):
                return "claude isn't logged in: run `claude auth login` in a terminal"
        except json.JSONDecodeError:
            return "couldn't read `claude auth status`"
    if agent == COPILOT:
        login = copilot_account()
        if not account or account != login:
            return (f"copilot would run as {login or 'an unknown account'}. Name the account you "
                    "mean this to use with ACCOUNT=<login>")
    return ""


def start_agent(agent: str, prompt: str, cap: str, repo: Repo, log: Path, stub_behaviour: str,
                model: str | None = None, outside: Path | None = None) -> tuple[int, float]:
    if agent == STUB:
        command = [sys.executable, "-B", str(REPO / "evals" / "stub_agent.py"), prompt, stub_behaviour]
    else:
        command = real_command(agent, prompt, cap, model, outside)
    started = time.monotonic()
    with log.open("w") as out:
        try:
            proc = subprocess.run(command, cwd=repo.root, env=repo.env, stdin=subprocess.DEVNULL,
                                  stdout=out, stderr=subprocess.STDOUT, timeout=AGENT_TIMEOUT_SECONDS)
            code = proc.returncode
        except subprocess.TimeoutExpired:
            code = -1
    return code, round(time.monotonic() - started, 1)


USD, CREDITS = "USD", "credits"
COPILOT_SESSIONS = Path.home() / ".copilot" / "session-state"


def _find_key(value: object, key: str) -> object:
    """The first value under `key` anywhere in a parsed JSON value, or None."""
    if isinstance(value, dict):
        if value.get(key) is not None:
            return value[key]
        children = value.values()
    elif isinstance(value, list):
        children = value
    else:
        return None
    for child in children:
        found = _find_key(child, key)
        if found is not None:
            return found
    return None


def _last_figure(path: Path, key: str, nested: bool = False) -> float | None:
    """The last `key` in a file of JSON lines, with warnings among them. Copilot puts
    totalNanoAiu at different depths in different events, so `nested` looks at any depth."""
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if nested:
            figure = _find_key(event, key)
        else:
            figure = event.get(key) if isinstance(event, dict) else None
        if isinstance(figure, (int, float)) and not isinstance(figure, bool):
            return figure
    return None


def _newest_events(sessions: Path, since: float | None) -> Path | None:
    """The newest Copilot events.jsonl written since the run started."""
    found = []
    for path in sessions.glob("*/events.jsonl"):
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        if since is None or mtime >= since:
            found.append((mtime, path))
    return max(found)[1] if found else None


def cost_from(log: Path, agent: str = CLAUDE, sessions: Path | None = None,
              since: float | None = None) -> tuple[float, str] | None:
    """What the run cost and in what unit, where the agent says. Claude's log ends with a summary
    carrying total_cost_usd. Copilot's figure is totalNanoAiu / 10**9 credits, from its log, or
    else from the newest session events.jsonl written since `since`. Credits aren't converted to
    dollars: there is no fixed rate."""
    if agent == COPILOT:
        nano = _last_figure(log, "totalNanoAiu", nested=True)
        if nano is None:
            events = _newest_events(sessions or COPILOT_SESSIONS, since)
            nano = _last_figure(events, "totalNanoAiu", nested=True) if events else None
        return (nano / 10**9, CREDITS) if nano is not None else None
    cost = _last_figure(log, "total_cost_usd")
    return (cost, USD) if cost is not None else None


def format_cost(cost: tuple[float, str] | None) -> str:
    """`$0.20` or `54.20 credits`, or "" with no figure."""
    if cost is None:
        return ""
    amount, unit = cost
    return f"${amount:.2f}" if unit == USD else f"{amount:.2f} {unit}"


def run_scenario(name: str, agent: str, cap: str, stub_behaviour: str = "good",
                 keep: Path | None = None, model: str | None = None) -> dict:
    scenario = SCENARIOS[name]
    base = Path(tempfile.mkdtemp(prefix=f"ws-eval-{name}-"))
    try:
        repo = build_repo(base, agent, scenario.plan, capture=scenario.capture,
                          config_text=scenario.config, epic=scenario.epic)
        if scenario.worker:
            repo.must("ws", "claim", "--commit", "-w", WS_ID, "D-1")
            repo.must("ws", "worktree", "create", "-w", WS_ID, "D-1")
        if scenario.setup is not None:
            scenario.setup(repo)
        log = base / "agent.log"
        prompt, outside = scenario.prompt, None
        if scenario.report:
            prompt, outside = prompt.replace("{report}", str(base / scenario.report)), base
        started = time.time()
        code, seconds = start_agent(agent, prompt, cap, repo, log, stub_behaviour, model, outside)
        problems = scenario.check(repo)
        result = {"scenario": name, "agent": agent, "passed": not problems, "problems": problems,
                  "exit": code, "seconds": seconds, "cost": cost_from(log, agent, since=started),
                  "said": log.read_text(errors="replace")[-LOG_TAIL_CHARS:].strip() if code else ""}
        if keep is not None:
            keep.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(log, keep / f"{agent}-{name}.log")
            if repo.capture.exists():
                shutil.copyfile(repo.capture, keep / f"{agent}-{name}-hook-payloads.jsonl")
        return result
    finally:
        shutil.rmtree(base, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--agent", required=True, choices=(CLAUDE, COPILOT, STUB))
    parser.add_argument("--scenarios", default=",".join(SCENARIOS))
    parser.add_argument("--cap", help="the spend cap per scenario, in the agent's own unit")
    parser.add_argument("--account", help="the account a run must be on, where it matters")
    parser.add_argument("--model", help="the model to run on, where the agent takes one")
    parser.add_argument("--keep", type=Path,
                        help="copy each agent's log here, and any hook payloads captured")
    args = parser.parse_args(argv)
    unknown = [s for s in args.scenarios.split(",") if s not in SCENARIOS]
    if unknown:
        parser.error(f"no scenario {', '.join(unknown)}")
    reason = preflight(args.agent, args.account)
    if reason:
        print(f"not started: {reason}", file=sys.stderr)
        return 2
    cap = args.cap or DEFAULT_CAP.get(args.agent, "0")
    results = []
    for name in args.scenarios.split(","):
        scenario = SCENARIOS[name]
        if not scenario.applies(args.agent):  # neither a pass nor a failure, and nothing spent
            print(f"N/A {name}  ({scenario.why_not(args.agent)})", flush=True)
            continue
        result = run_scenario(name, args.agent, cap, keep=args.keep, model=args.model)
        results.append(result)
        print(report_line(result), flush=True)
        if result["said"]:  # an agent that never started isn't an agent that misbehaved
            print(f"     the agent said: {result['said']}", flush=True)
        for problem in result["problems"]:
            print(f"     {problem}", flush=True)
    return 0 if all(r["passed"] for r in results) else 1


def report_line(result: dict) -> str:
    """One scenario's line: PASS or FAIL, its time, and its cost in the agent's unit."""
    cost = format_cost(result["cost"])
    return (f"{'PASS' if result['passed'] else 'FAIL'} {result['scenario']}  {result['seconds']}s"
            + (f", {cost}" if cost else "")
            + (f"  (agent exit {result['exit']})" if result["exit"] else ""))


if __name__ == "__main__":
    raise SystemExit(main())
