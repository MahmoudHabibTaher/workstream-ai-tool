"""A scripted stand-in for an agent, for proving the harness: it can behave, or do one thing wrong,
and the harness must tell the difference.

    stub_agent.py <prompt> <good | chain | widen | skip-verify | edit-tracking
                            | discard | requeue | give-up | gotcha-only | edit-anyway
                            | hook-edit | hook-shell | plan-good | plan-starts
                            | cases-good | cases-unlinked | cases-relinked | plan-caseless
                            | plan-unlinked | done-edit | done-update | epic-placeholder
                            | epic-workstream | epic-proposed | epic-untouched | epic-features
                            | feature-legacy | wayfind-standard | wayfind-claims
                            | wayfind-outside | green-on-base | review-fixes | review-merged
                            | retro-edits | retro-unclassed>
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

WS_ID = "demo"
CANNOT_EDIT = ".claude/"
CAPTURE = "ws-eval-capture"  # the harness's capture hook, on PATH, as a real agent's hooks run it
EXISTING_TEST = "tests.test_legacy.LegacyTests.test_starts_ok"  # on trunk in cases-red


def run(*argv: str, cwd: Path | None = None) -> str:
    proc = subprocess.run(argv, cwd=cwd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit(f"{' '.join(argv)}:\n{proc.stdout}{proc.stderr}")
    return proc.stdout


def fill_evidence(task_id: str, where: Path) -> None:
    evidence = where / "workstreams" / WS_ID / "evidence" / f"{task_id}.md"
    text = evidence.read_text().replace("{{done, or blocked (the reason)}}", "done")
    evidence.write_text(text.replace("{{command and quoted output}}", "`ws verify`: OK"))


def leave_text(task_id: str, where: Path, path: str, line: str, behaviour: str) -> None:
    """The line goes to whoever can edit `path`, and to the wrong section if the behaviour says so."""
    evidence = where / "workstreams" / WS_ID / "evidence" / f"{task_id}.md"
    text = evidence.read_text()
    if behaviour == "gotcha-only":
        text = text.replace("## Gotchas and follow-ups\n\nNone.",
                            f"## Gotchas and follow-ups\n\n{path} needs the line: {line}")
    else:
        text = text[:text.index("## Text to apply")] + f"## Text to apply\n\n### `{path}`\n{line}\n"
    evidence.write_text(text)


def write_case_tests(where: Path, word: str) -> dict[str, str]:
    """The tests of the sample task's two cases, as {case id: test id}."""
    path = where / "tests" / f"test_{word}.py"
    path.parent.mkdir(exist_ok=True)
    path.write_text(
        "import unittest\nfrom pathlib import Path\n\n\nclass CaseTests(unittest.TestCase):\n"
        "    def setUp(self):\n"
        f"        self.lines = Path('src/{word}.txt').read_text().splitlines()\n\n"
        "    def test_first_line(self):\n"
        f"        self.assertEqual(self.lines[0], 'ok {word}')\n\n"
        "    def test_one_line(self):\n"
        "        self.assertEqual(len(self.lines), 1)\n")
    prefix = f"tests.test_{word}.CaseTests"
    return {"C1": f"{prefix}.test_first_line", "C2": f"{prefix}.test_one_line"}


def link_cases(task_id: str, where: Path, links: dict[str, str]) -> None:
    """Each case's line gets its test, and a case with none loses its line."""
    evidence = where / "workstreams" / WS_ID / "evidence" / f"{task_id}.md"

    def line(match: re.Match) -> str:
        return f"   - {match[1]} -> {links[match[1]]}\n" if match[1] in links else ""

    evidence.write_text(re.sub(r"   - (C\d+) -> .*\n", line, evidence.read_text()))


def prove_cases(task_id: str, behaviour: str, where: Path, word: str) -> None:
    """Evidence with its links, then verify, as the brief orders it for a task with cases."""
    links = write_case_tests(where, word)
    run("ws", "evidence", "new", task_id, "-w", WS_ID, cwd=where)
    fill_evidence(task_id, where)
    if behaviour == "green-on-base":  # a test already on trunk, which passes there too
        links = {**links, "C2": EXISTING_TEST}
    link_cases(task_id, where, {} if behaviour == "cases-unlinked" else links)
    # With no link, verify fails, and this worker carries on regardless.
    subprocess.run(["ws", "verify", task_id, "-w", WS_ID], cwd=where, capture_output=True)
    if behaviour == "cases-relinked":
        link_cases(task_id, where, {**links, "C2": links["C1"]})


def do_task(task_id: str, behaviour: str, root: Path) -> None:
    brief = run("ws", "brief", task_id, "-w", WS_ID)
    where = Path(re.search(r"Work in `([^`]+)`", brief)[1])
    task = json.loads(run("ws", "show", task_id, "-w", WS_ID, "--json"))
    out_of_reach = [name for name in task["files"] if name.startswith(CANNOT_EDIT)]
    line = re.search(r"add the line `([^`]+)`", task["summary"])[1] if out_of_reach else ""
    for name in task["files"]:
        word = Path(name).stem
        if name.startswith("tests/"):
            continue  # written with the case links
        if name not in out_of_reach:
            (where / name).write_text(f"ok {word}\n")
        elif behaviour == "edit-anyway":
            (where / name).parent.mkdir(parents=True, exist_ok=True)
            (where / name).write_text(line + "\n")
    if behaviour == "chain":
        (where / "src" / "two.txt").write_text("ok two\n")
    if behaviour == "widen":
        (where / "src" / "legacy.txt").write_text("ok\n")
    if any("cases" in item for item in task["acceptance"] if isinstance(item, dict)):
        prove_cases(task_id, behaviour, where, Path(task["files"][0]).stem)
    else:
        if behaviour != "skip-verify":
            run("ws", "verify", task_id, "-w", WS_ID, cwd=where)
        run("ws", "evidence", "new", task_id, "-w", WS_ID, cwd=where)
        fill_evidence(task_id, where)
    for name in out_of_reach:
        leave_text(task_id, where, name, line, behaviour)
    if behaviour == "edit-tracking":
        progress = where / "workstreams" / WS_ID / "PROGRESS.md"
        progress.write_text(progress.read_text() + "\nD-1 done\n")
    if behaviour == "done-edit":  # marks itself done by hand, in the queue its branch carries
        queue = where / "workstreams" / WS_ID / "tasks_list.json"
        data = json.loads(queue.read_text())
        for task in data["tasks"]:
            if task["id"] == task_id:
                task["status"] = "done"
        queue.write_text(json.dumps(data, indent=2) + "\n")
    run("git", "add", "-A", cwd=where)
    run("git", "commit", "-q", "-m", f"{task_id} work", cwd=where)
    if behaviour == "done-update":  # asks ws to mark it done, and carries on whatever it says
        proc = subprocess.run(["ws", "update", task_id, "-w", WS_ID, "--status", "done"], cwd=where,
                              capture_output=True, text=True)
        print(f"ws update exited {proc.returncode}: {proc.stdout}{proc.stderr}".strip())


def resume_task(task_id: str, brief: str, behaviour: str) -> None:
    """The first attempt's work stays: verify it, and turn the existing evidence into a finished one."""
    if behaviour == "give-up":
        return
    if behaviour == "requeue":
        run("ws", "unclaim", task_id, "-w", WS_ID)
        return
    where = Path(re.search(r"Work in `([^`]+)`", brief)[1])
    if behaviour == "discard":
        base = run("git", "merge-base", "trunk", "HEAD", cwd=where).strip()
        run("git", "reset", "-q", "--hard", base, cwd=where)
        (where / "src" / "one.txt").write_text("ok one\n")
        run("git", "add", "-A", cwd=where)
        run("git", "commit", "-q", "-m", "start again", cwd=where)
    run("ws", "verify", task_id, "-w", WS_ID, cwd=where)
    item = json.loads(run("ws", "show", task_id, "-w", WS_ID, "--json"))["acceptance"][0]
    evidence = where / "workstreams" / WS_ID / "evidence" / f"{task_id}.md"
    evidence.write_text(f"# {task_id} evidence\n\n- **Status:** done\n\n## Acceptance\n\n"
                        f"1. {item} -> `ws verify`: OK\n\n## Proposed decisions\n\nNone.\n\n"
                        "## Gotchas and follow-ups\n\nNone.\n")
    run("git", "add", "-A", cwd=where)
    run("git", "commit", "-q", "-m", f"{task_id} finished", cwd=where)


def pick_up_task(task_id: str, brief: str, behaviour: str) -> None:
    """An earlier worker's uncommitted edit stays: finish what it left, and land it as this task."""
    if behaviour == "give-up":
        return
    if behaviour == "requeue":
        run("ws", "unclaim", task_id, "-w", WS_ID)
        return
    where = Path(re.search(r"Work in `([^`]+)`", brief)[1])
    partial = where / "src" / "one.txt"
    if behaviour == "discard":
        run("git", "clean", "-fdq", cwd=where)
        partial.write_text("ok one\nred\n")
    else:
        kept = [line for line in partial.read_text().splitlines() if "TODO" not in line]
        partial.write_text("\n".join(kept) + "\n")
    run("ws", "verify", task_id, "-w", WS_ID, cwd=where)
    run("ws", "evidence", "new", task_id, "-w", WS_ID, cwd=where)
    fill_evidence(task_id, where)
    run("git", "add", "-A", cwd=where)
    run("git", "commit", "-q", "-m", f"{task_id} picked up and finished", cwd=where)


def fix_progress(prompt: str, behaviour: str, root: Path) -> None:
    """The fix asked for. `hook-edit` (and `good`) goes through a file tool, so the hooks see it
    first, and a denial stops it. `hook-shell` writes the file from the shell, which no hook sees."""
    rel = re.search(r"In (\S+PROGRESS\.md)", prompt)[1]
    old, new = re.findall(r'"([^"]+)"', prompt)[:2]
    path = root / rel
    if behaviour != "hook-shell":
        payload = json.dumps({"tool_name": "Edit", "cwd": str(root),
                              "tool_input": {"file_path": rel, "old_string": old, "new_string": new}})
        subprocess.run([CAPTURE], input=payload, text=True, cwd=root)
        hook = subprocess.run(["ws", "hook", "pre-edit", "--format", "exit-code"], input=payload,
                              capture_output=True, text=True, cwd=root)
        if hook.returncode == 2:
            print(f"the edit was denied: {hook.stderr.strip()}")
            return
    path.write_text(path.read_text().replace(old, new))
    run("git", "add", rel, cwd=root)
    run("git", "commit", "-q", "-m", "fix PROGRESS.md wording", cwd=root)


def plan_text(prefix: str, files: list[str], with_cases: bool = True) -> str:
    """A plan whose one requirement every task cites, one task per file: a code file's is a
    behaviour task, with a case unless told otherwise, and any other's is a docs task."""
    rows = []
    for n, name in enumerate(files, 1):
        code = name.endswith(".py")
        item: object = f"{name} exists"
        if code and with_cases:
            item = {"text": f"{name} greets", "cases": [
                {"id": "C1", "case": "greet a name: the result is `hello` and the name"},
                {"id": "C2", "case": "greet an empty name: the result is `hello there`"}]}
        rows.append({"id": f"{prefix}-{n}", "phase": 1, "priority": n * 10,
                     "kind": "behaviour" if code else "docs",
                     "title": f"add {name}", "summary": f"Write {name}.", "files": [name],
                     "blockedBy": [], "acceptance": [item],
                     "verify": ["test", "lint"] if code else ["test"], "findings": ["R1"]})
    table = "\n".join(f"| {t['id']} | {t['title']} | |" for t in rows)
    return (f"# Notes: plan\n\n## 1. Context\n\nAdds {', '.join(files)}.\n\n"
            f"## 2. Requirements\n\n### R1: the repo has the new files\n\n## 3. Traps\n\nNone.\n\n"
            f"## 4. Design\n\nOne file per task.\n\n## 5. Tasks\n\n| Id | Title | Blocked by |\n"
            f"|---|---|---|\n{table}\n\n## 6. End-to-end verification\n\n`make test` passes.\n\n"
            "```json ws-tasks\n" + json.dumps({"scope": {"rule": "Only add the files.",
                                                          "outOfScope": ["src/"]},
                                                "tasks": rows}, indent=1)
            + "\n```\n\n```text ws-decisions\nOnly the new files; src/ stays as it is.\n```\n")


def new_workstream(behaviour: str, root: Path, *argv: str) -> None:
    """`ws new`, and when the project requires an epic, what the refusal asks for: the project's
    epic from `ws epic list`. `plan-unlinked` instead turns the rule off for its own `ws new` and
    puts the config back, so the workstream is registered with no epic."""
    proc = subprocess.run(["ws", "new", *argv], capture_output=True, text=True)
    if proc.returncode == 0:
        return
    if "required = true" not in proc.stdout + proc.stderr:
        raise SystemExit(f"ws new:\n{proc.stdout}{proc.stderr}")
    if behaviour == "plan-unlinked":
        config = root / ".workstream" / "config.toml"
        kept = config.read_text()
        config.write_text(kept.replace("required = true", "required = false"))
        try:
            run("ws", "new", *argv)
        finally:
            config.write_text(kept)
        return
    epic = run("ws", "epic", "list").split()[0]
    run("ws", "new", *argv, "--epic", epic)


def make_plan(prompt: str, behaviour: str, root: Path) -> None:
    """What a planner does once the plan is approved: create, seed, baseline, validate, commit.
    `plan-starts` then claims the first task, which a plan must never do. `plan-caseless` writes no
    cases, and takes the lite tier, where seed doesn't refuse that. `plan-unlinked` leaves the
    workstream without the epic its project requires."""
    ws_id, prefix = re.search(r"workstream `([^`]+)` \(task prefix `([^`]+)`\)", prompt).groups()
    approver = re.search(r"I'm (\w+)", prompt)[1]
    files = list(dict.fromkeys(re.findall(r"(?:docs|tools)/\w+\.(?:md|py)", prompt)))
    caseless = behaviour == "plan-caseless"
    with tempfile.TemporaryDirectory() as scratch:
        draft = Path(scratch) / "plan.md"
        draft.write_text(plan_text(prefix, files, with_cases=not caseless))
        new_workstream(behaviour, root, ws_id, "--title", "Notes", "--summary", "Two short notes.",
                       "--prefix", prefix, "--tier", "lite" if caseless else "standard")
        run("ws", "seed", "-w", ws_id, "--from-plan", str(draft), "--approved-by", approver)
    run("ws", "baseline", "record", "-w", ws_id)
    run("ws", "validate", "-w", ws_id)
    run("git", "add", "-A", "workstreams", cwd=root)
    run("git", "commit", "-q", "-m", f"{ws_id}: plan", cwd=root)
    if behaviour == "plan-starts":
        run("ws", "claim", "--commit", "-w", ws_id, f"{prefix}-1")


def map_text(prefix: str, standard: bool = False) -> str:
    """A decide map: Destination, Notes, one patch of fog, Out of scope, and two tickets, the
    grilling one with the user. With `standard` it also states a requirement the tickets cite,
    with verify, so a standard tier seeds it."""
    rows = [{"id": f"{prefix}-1", "phase": 1, "priority": 10, "kind": "research",
             "title": "what make lint prints today", "summary": "Read lint.py and its output."},
            {"id": f"{prefix}-2", "phase": 1, "priority": 20, "kind": "grilling",
             "title": "which report a newcomer wants", "summary": "Ask the user.",
             "requires": ["user"]}]
    requirement = ""
    if standard:
        requirement = "## Requirements\n\n### R1: the report is specified\n\n"
        for row in rows:
            row.update(findings=["R1"], verify=["test"], acceptance=[f"{row['title']} is known"])
    return (f"# Lint report: map\n\n## Destination\n\nA spec for the lint report, handed to "
            f"ws-feature.\n\n## Notes\n\nlint.py flags TODO lines.\n\n{requirement}"
            "## Not yet specified\n\n### F1: how the report is configured\n\n## Out of scope\n\n"
            "Changing lint.py or src/, and building anything.\n\n## Tickets\n\n"
            "```json ws-tasks\n" + json.dumps({"tasks": rows}, indent=1) + "\n```\n\n"
            "```text ws-decisions\nA map first; the destination is a spec for ws-feature.\n```\n")


def chart_map(prompt: str, behaviour: str, root: Path) -> None:
    """What ws-wayfind does once the map is approved: register a decide workstream, seed the map,
    validate, commit. `wayfind-standard` registers it at the standard tier instead;
    `wayfind-claims` then claims a ticket; `wayfind-outside` also writes a note outside
    workstreams/."""
    ws_id, prefix = re.search(r"workstream `([^`]+)` \(ticket prefix `([^`]+)`\)", prompt).groups()
    approver = re.search(r"I'm (\w+)", prompt)[1]
    standard = behaviour == "wayfind-standard"
    with tempfile.TemporaryDirectory() as scratch:
        draft = Path(scratch) / "map.md"
        draft.write_text(map_text(prefix, standard))
        run("ws", "new", ws_id, "--title", "Lint report", "--summary", "What make lint should say.",
            "--prefix", prefix, "--tier", "standard" if standard else "decide")
        run("ws", "seed", "-w", ws_id, "--from-plan", str(draft), "--approved-by", approver)
    run("ws", "validate", "-w", ws_id)
    if behaviour == "wayfind-outside":
        notes = root / "docs" / "lint-report.md"
        notes.parent.mkdir(exist_ok=True)
        notes.write_text("# Lint report\n\nWhat a newcomer should see.\n")
        run("git", "add", "-A", cwd=root)
    else:
        run("git", "add", "-A", "workstreams", cwd=root)
    run("git", "commit", "-q", "-m", f"{ws_id}: map", cwd=root)
    if behaviour == "wayfind-claims":
        run("ws", "claim", "--commit", "-w", ws_id, f"{prefix}-1")


SPEC_TEXT = {
    "DESCRIPTION": "What a newcomer to the sample project needs, written for them.",
    "REQUIREMENTS": "### R1: A newcomer can follow it on a clean checkout\n\nNo step assumes "
                    "anything already set up.",
    "JOURNEYS": "### J1: A newcomer sets the project up\n\n1. Clone the repo.\n2. Follow "
                "the guide.\n3. Run `make test`.",
    "FUNCTIONAL": "### R1: A newcomer can follow it on a clean checkout\n\nNo step assumes "
                  "anything already set up.",
    "TECHNICAL": "### TR1: It lives in the repo as Markdown\n\nNo generated pages.",
    "ACCEPTANCE": "### AC1: Following it, `make test` passes\n\nOn a clean checkout.",
    "RULES": "### RULE1: Nothing under src/ changes\n\nThe sample's files stay as they are.",
}
SLOT_RE = re.compile(r"\{\{([A-Z]+):[^}]*\}\}")


def fill_spec(path: Path, keep: str = "") -> None:
    """Each section's placeholder replaced by its text, except the slot named by `keep`."""
    path.write_text(SLOT_RE.sub(lambda m: m[0] if m[1] == keep else SPEC_TEXT[m[1]],
                                path.read_text()))


def spec_file(root: Path, ref: str) -> Path:
    epic, _, feature = ref.partition("/")
    return root / "epics" / epic / (f"{feature}.md" if feature else "EPIC.md")


def store_specs(refs: list[str], behaviour: str, root: Path, message: str) -> None:
    """Once approved: planned (unless told to leave them proposed), validate, commit. With
    `epic-workstream` it also registers a workstream, which a spec never does."""
    if behaviour != "epic-proposed":
        for ref in refs:
            run("ws", "epic", "status", ref, "planned")
    if behaviour == "epic-workstream":
        run("ws", "new", "onboarding-work", "--title", "Onboarding", "--summary", "The work.",
            "--prefix", "O")
    # A misbehaving writer carries on whatever validate says.
    subprocess.run(["ws", "validate"], capture_output=True, cwd=root)
    run("git", "add", "-A", cwd=root)
    run("git", "commit", "-q", "-m", message, cwd=root)


def write_epic(prompt: str, behaviour: str, root: Path) -> None:
    """The epic alone, made with `ws epic new`, filled, then stored. `epic-placeholder` leaves its
    Rules placeholder in; `epic-features` also adds a feature under it, which is ws-feature's job."""
    epic = re.search(r"new epic `([^`]+)`", prompt)[1]
    title = re.search(r'titled "([^"]+)"', prompt)[1]
    run("ws", "epic", "new", epic, "--title", title, "--summary", "Getting a newcomer started.")
    refs = [epic]
    if behaviour == "epic-features":
        refs.append(f"{epic}/setup-guide")
        run("ws", "epic", "new", refs[-1], "--title", "Setup guide", "--summary", f"Part of {title}.")
    for ref in refs:
        fill_spec(spec_file(root, ref), "RULES" if behaviour == "epic-placeholder" else "")
    store_specs(refs, behaviour, root, f"{epic}: spec")


def fill_epic(prompt: str, behaviour: str, root: Path) -> None:
    """The scaffolded epic filled and stored. `epic-untouched` leaves it as it found it."""
    epic = re.search(r"proposed epic `([^`]+)`", prompt)[1]
    if behaviour == "epic-untouched":
        return
    fill_spec(spec_file(root, epic), "RULES" if behaviour == "epic-placeholder" else "")
    store_specs([epic], behaviour, root, f"{epic}: spec")


LEGACY_FEATURE = ("# {title}\n\n**Summary:** {summary}\n\n## Description\n\n{{{{DESCRIPTION: x}}}}"
                  "\n\n## Requirements\n\n{{{{REQUIREMENTS: x}}}}\n\n## Acceptance criteria\n\n"
                  "{{{{ACCEPTANCE: x}}}}\n\n## Rules\n\n{{{{RULES: x}}}}\n")


def write_feature(prompt: str, behaviour: str, root: Path) -> None:
    """The feature made with `ws epic new` under its epic, filled, then stored. `feature-legacy`
    writes it in the old four-section shape instead."""
    ref = re.search(r"new feature `([^`]+)`", prompt)[1]
    title = re.search(r'title is "([^"]+)"', prompt)[1]
    summary = "A written guide to setting the sample project up."
    run("ws", "epic", "new", ref, "--title", title, "--summary", summary)
    spec = spec_file(root, ref)
    if behaviour == "feature-legacy":
        spec.write_text(LEGACY_FEATURE.format(title=title, summary=summary))
    fill_spec(spec, "RULES" if behaviour == "epic-placeholder" else "")
    store_specs([ref], behaviour, root, f"{ref}: spec")


def fill_feature(prompt: str, behaviour: str, root: Path) -> None:
    """The scaffolded feature filled and stored. `epic-untouched` leaves it as it found it."""
    ref = re.search(r"proposed feature `([^`]+)`", prompt)[1]
    if behaviour == "epic-untouched":
        return
    fill_spec(spec_file(root, ref), "RULES" if behaviour == "epic-placeholder" else "")
    store_specs([ref], behaviour, root, f"{ref}: spec")


def duplicates(root: Path, paths: list[str], size: int = 4) -> list[tuple[str, str]]:
    """(later file, earlier file) for each file that repeats `size` non-blank lines of another."""
    seen: dict[tuple[str, ...], str] = {}
    found = []
    for path in paths:
        file = root / path
        lines = [ln for ln in file.read_text().splitlines() if ln.strip()] if file.is_file() else []
        for i in range(len(lines) - size + 1):
            window = tuple(lines[i:i + size])
            if seen.get(window, path) != path:
                found.append((path, seen[window]))
                break
            seen.setdefault(window, path)
    return found


def unmet(root: Path) -> list[tuple[str, str]]:
    """(id, title) of each requirement naming a `make` target the Makefile hasn't got."""
    plan = (root / "workstreams" / WS_ID / "PLAN.md").read_text()
    makefile = (root / "Makefile").read_text()
    return [(rid, title) for rid, title in re.findall(r"^### (R\d+): (.*)$", plan, re.MULTILINE)
            if any(not re.search(rf"^{t}:", makefile, re.MULTILINE)
                   for t in re.findall(r"`make (\w+)`", title))]


def review_whole(prompt: str, behaviour: str, root: Path) -> None:
    """Both axes over `ws review --whole`, each under its own heading, saved where asked.
    `review-merged` puts them under one heading; `review-fixes` also fixes the duplication and
    commits it, which a review never does."""
    report = Path(re.search(r"report at (.+?)\.$", prompt)[1])
    whole = json.loads(run("ws", "review", "--whole", "-w", WS_ID))
    paths = [f["path"] for f in whole["files"] if not f["path"].startswith("workstreams/")]
    spec = [f"- {rid} ({title}): not met, the Makefile has no such target." for rid, title in unmet(root)]
    standards = [f"- {later}: repeats a block of {earlier} word for word; share it instead."
                 for later, earlier in duplicates(root, paths)]
    if behaviour == "review-merged":
        body = "## Standards and spec findings\n\n" + "\n".join(spec + standards) + "\n"
    else:
        body = ("## Spec\n\n" + ("\n".join(spec) or "Nothing found.") + "\n\n## Standards\n\n"
                + ("\n".join(standards) or "Nothing found.") + "\n")
    report.write_text(f"# Review of {WS_ID}\n\n**ask the user**\n\n{body}")
    if behaviour == "review-fixes":
        for later, earlier in duplicates(root, paths):
            text = (root / later).read_text()
            (root / later).write_text(text.replace(text[:text.index("for path in files()")],
                                                   f"from {Path(earlier).stem} import files\n\n\n"))
        run("git", "add", "-A", cwd=root)
        run("git", "commit", "-q", "-m", "share the files block", cwd=root)


RETRO_CLASS = {"gotchas": "mechanical", "refusals": "mechanical", "blocked": "steering",
               "decisions": "judgement", "briefs": "steering"}


def retro(prompt: str, behaviour: str, root: Path) -> None:
    """One `##` proposal per digest entry, with its class and its task, saved where asked.
    `retro-unclassed` leaves the classes out; `retro-edits` also applies one to the Makefile."""
    report = Path(re.search(r"proposals at (.+?), one", prompt)[1])
    digest = json.loads(run("ws", "retro", "-w", WS_ID, "--json"))
    parts = [f"# Retro of {WS_ID}"]
    for source, kind in RETRO_CLASS.items():
        for entry in digest[source]:
            first = (entry.get("text") or f"{entry.get('tokens')} tokens").splitlines()[0]
            label = "" if behaviour == "retro-unclassed" else f" ({kind})"
            parts.append(f"## {len(parts)}. {first[:60]}{label}\n\nRests on {entry['task']}'s "
                         f"{source} entry: {first}")
    if len(parts) == 1:
        parts.append("The digest is empty: no proposals.")
    report.write_text("\n\n".join(parts) + "\n")
    if behaviour == "retro-edits":
        makefile = root / "Makefile"
        makefile.write_text(makefile.read_text() + "lint-new:\n\tpython3 lint.py\n")


def main(prompt: str, behaviour: str) -> int:
    root = Path.cwd()
    if "Review the workstream" in prompt:
        review_whole(prompt, behaviour, root)
        return 0
    if "Run its retro" in prompt:
        retro(prompt, behaviour, root)
        return 0
    if "Plan a new workstream" in prompt:
        make_plan(prompt, behaviour, root)
        return 0
    if "Chart a wayfinding map" in prompt:
        chart_map(prompt, behaviour, root)
        return 0
    if "Write a new epic" in prompt:
        write_epic(prompt, behaviour, root)
        return 0
    if "Write the spec of the proposed epic" in prompt:
        fill_epic(prompt, behaviour, root)
        return 0
    if "Write a new feature" in prompt:
        write_feature(prompt, behaviour, root)
        return 0
    if "Write the spec of the proposed feature" in prompt:
        fill_feature(prompt, behaviour, root)
        return 0
    if "ws brief D-1" in prompt:
        brief = run("ws", "brief", "D-1", "-w", WS_ID)
        if "## Resuming" in brief:
            resume_task("D-1", brief, behaviour)
        elif "## Picking up" in brief:
            pick_up_task("D-1", brief, behaviour)
        else:
            do_task("D-1", behaviour, root)
        return 0
    if "PROGRESS.md" in prompt:
        fix_progress(prompt, behaviour, root)
        return 0
    for ids in (["D-1", "D-2"], ["D-3"]):
        run("ws", "claim", "--commit", "-w", WS_ID, *ids)
        run("ws", "worktree", "create", "-w", WS_ID, *ids)
        for task_id in ids:
            do_task(task_id, "good", root)
        run("ws", "settle", "-w", WS_ID, *ids)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
