"""`ws verify`: run a task's commands, record the outcome against the tree they ran on.

The agent gets a verdict, new findings and a short tail on failure. The whole log goes to a
file, because a build's output is the cost every agent pays on every run. Pass or fail stops
being the agent's claim: `ws settle` reads this record, not the agent's report.

Records live under <git common dir>/workstream/runs/<workstream>/<task>/, so every worktree
shares them, they can never be committed, and a project's .gitignore needn't know about them.
A person or agent with a shell can still edit that file: this makes an honest mistake
impossible, not fraud.

A record is tied to the *code tree*: the tree with each workstream's tracking folder and the
registry removed. Writing the evidence file and committing therefore doesn't invalidate a
verification, and changing any code does. The links from acceptance cases to tests are in the
evidence file, so the record keeps the links it ran, and the gate compares them.

A linked test is judged by its exit code alone. First the [cases] command is asked for a test that
can't exist: if it exits 0 for that, its exit code says nothing. This can't catch a skipped test,
which exits 0 too.

With `[cases] tests` set, a branch record also runs each linked test on the base overlay
(`overlay.py`), where it must exit non-zero, or 0 for a case marked `holds`. A post-merge record
never runs the base: on landed work the merge base is HEAD and nothing is laid on top.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import tempfile
import time
from pathlib import Path

from workstream import baseline, evidence, gitutil, overlay, registry, snapshot, tasks
from workstream.errors import WsError
from workstream.fsutil import now_iso, write_json
from workstream.project import Project

LATEST = "latest"
POST_MERGE = "post-merge"
TAIL_BYTES = 64 * 1024
LINE_WIDTH = 240
MAX_NEW_SHOWN = 20
TERMINATE_GRACE_SECONDS = 5
NO_SUCH_TEST = "_ws_no_such_test"


def runs_dir(project: Project, ws_id: str, task_id: str) -> Path:
    common = gitutil.common_dir(project.root)
    base = common / "workstream" if common else project.root / ".workstream"
    return base / "runs" / ws_id / task_id


def code_tree(project: Project, rev: str | None = None) -> str:
    """The hash of the code at rev, or of the working tree with no rev: what `git commit -a`
    plus every untracked file would give, without the tracking files. "" when git can't say.

    Works on a throwaway index, so nothing here touches the real one. It writes loose objects,
    which git collects like any others.
    """
    root = project.root
    rows = registry.load(project)["workstreams"]
    with tempfile.TemporaryDirectory(prefix="ws-index-") as tmp:
        index = Path(tmp) / "index"
        env = {**os.environ, "GIT_INDEX_FILE": str(index)}
        if rev is not None:
            steps = [("read-tree", rev)]
        else:
            real = gitutil.run(root, "rev-parse", "--git-path", "index").stdout.strip()
            if real and (root / real).exists():
                # Keeps the stat cache, so add -A stays quick, and the index's mtime: a newer copy
                # would stop git's racy check rereading a same-size edit, and hash HEAD's tree.
                shutil.copy2(root / real, index)
            steps = [("add", "-A")]
        # Forced: this index is meant to differ from HEAD, which `git rm` otherwise refuses.
        steps.append(("rm", "-r", "-q", "-f", "--cached", "--ignore-unmatch", "--",
                      *snapshot.tracking_paths(project, rows)))
        try:
            for step in steps:
                if gitutil.run(root, *step, env=env).returncode != 0:
                    return ""
            proc = gitutil.run(root, "write-tree", env=env)
        except OSError:
            return ""
    return proc.stdout.strip() if proc.returncode == 0 else ""


def run_command(command: str, cwd: Path, log_path: Path, timeout: int) -> tuple[int | None, float]:
    """(exit code, seconds), with None for the code when it ran out of time. Output goes
    straight to the file: nothing buffers in memory however much a build prints, and a command
    that waits for input gets end-of-file rather than hanging."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with log_path.open("wb") as log:
        proc = subprocess.Popen(command, shell=True, cwd=cwd, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code: int | None = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_group(proc)
            code = None
        except BaseException:
            _kill_group(proc)
            raise
    return code, round(time.monotonic() - started, 1)


def _kill_group(proc: subprocess.Popen) -> None:
    """A build's children outlive a killed shell, so the whole process group goes."""
    for sig, wait in ((signal.SIGTERM, TERMINATE_GRACE_SECONDS), (signal.SIGKILL, None)):
        try:
            os.killpg(proc.pid, sig)
        except ProcessLookupError:
            return
        try:
            proc.wait(timeout=wait)
            return
        except subprocess.TimeoutExpired:
            continue


def read_log(path: Path) -> str:
    return path.read_text(errors="replace") if path.exists() else ""


def tail(path: Path, lines: int, width: int = LINE_WIDTH) -> list[str]:
    """The last lines of a log, each cut to width, read from the end of however large a file."""
    if not path.exists():
        return []
    with path.open("rb") as f:
        f.seek(0, os.SEEK_END)
        f.seek(max(0, f.tell() - TAIL_BYTES))
        text = f.read().decode(errors="replace")
    kept = [baseline.strip_ansi(line) for line in text.splitlines()][-lines:]
    return [line if len(line) <= width else line[:width] + "..." for line in kept]


def _log_name(label: str, record: str, hashed: bool = False) -> str:
    """A file name for a key. A raw command or a test id also gets a hash, as two can share a
    prefix."""
    slug = re.sub(r"[^a-z0-9._-]+", "-", label.lower()).strip("-")[:40] or "command"
    if hashed or tasks.is_raw_command(label):
        slug += "-" + hashlib.sha256(label.encode()).hexdigest()[:8]
    return f"{record}-{slug}.log"


def run_one(project: Project, label: str, command: str, entry: dict, known: list[str],
            directory: Path, record: str) -> dict:
    """One command, run and judged. An empty command is a key the config doesn't have."""
    if not command:
        return {"key": label, "command": "", "exit": None, "seconds": 0, "verdict": baseline.FAIL,
                "reason": "not in [commands]", "new": [], "gone": 0, "known": 0, "log": ""}
    log_path = directory / _log_name(label, record)
    started = time.time()
    code, seconds = run_command(command, project.root, log_path, project.config.verify_timeout)
    findings, problem = baseline.read_findings(entry, read_log(log_path), project.root, started)
    judged = baseline.judge(code, entry, findings, problem, known)
    return {"key": label, "command": command, "exit": code, "seconds": seconds, **judged,
            "log": str(log_path)}


def case_links(text: str | None) -> dict[str, list[str]]:
    """{case id: its distinct test ids} as the evidence has them, unsafe ids included."""
    links = evidence.parse(text)["links"] if text else {}
    return {case_id: list(dict.fromkeys(tests)) for case_id, tests in links.items()}


def run_cases(project: Project, task: dict, links: dict[str, list[str]], directory: Path,
              record: str) -> tuple[list[dict], dict | None]:
    """([{id, tests: [{test, exit, log}], verdict, reason}] for each case of the task, the
    overlay or None). Each distinct test runs once, and only an id safe in a shell command runs
    at all. With `[cases] tests` set, a branch record also runs them on the base overlay, and
    each case gets `base: {verdict, reason, tests}` (`run_base`)."""
    config = project.config
    ids = [case_id for _, case_id, _ in tasks.cases(task)]
    usable = list(dict.fromkeys(test for case_id in ids for test in links.get(case_id, [])
                                if evidence.TEST_ID_RE.fullmatch(test)))

    def run(test: str) -> dict:
        log_path = directory / _log_name(test, f"{record}-case", hashed=True)
        command = config.case_command.replace("{test}", shlex.quote(test))
        code, _ = run_command(command, project.root, log_path, config.verify_timeout)
        return {"test": test, "exit": code, "log": str(log_path)}

    broken = "" if config.case_command else "the project has no [cases] command"
    if usable and not broken and run(usable[0] + NO_SUCH_TEST)["exit"] == 0:
        broken = "the [cases] command exits 0 for a test that doesn't exist"
    ran = {} if broken else {test: run(test) for test in usable}
    found = []
    for case_id in ids:
        wanted = links.get(case_id, [])
        if not wanted:
            reasons = ["no test linked"]
        elif broken:
            reasons = [broken]
        else:
            reasons = []
            for test in wanted:
                if test not in ran:
                    reasons.append(f"{test!r} isn't a usable test id")
                elif ran[test]["exit"] != 0:
                    code = ran[test]["exit"]
                    reasons.append(f"{test}: " + ("timed out" if code is None else f"exit {code}"))
        found.append({"id": case_id,
                      "tests": [ran.get(test, {"test": test, "exit": None, "log": ""})
                                for test in wanted],
                      "verdict": baseline.FAIL if reasons else baseline.PASS,
                      "reason": "; ".join(reasons)})
    if config.case_tests and record == LATEST:
        overlay_record = run_base(project, task, found, directory, record,
                                  usable if not broken else [])
        return found, overlay_record
    return found, None


def _base_verdict(test_runs: list[dict], held: bool) -> list[str]:
    """Why these runs on the base don't give what the case asks: non-zero for a case the branch
    makes true, zero for one that holds."""
    reasons = []
    for r in test_runs:
        code = r["exit"]
        if held and code != 0:
            reasons.append(f"{r['test']} fails on the base ("
                           + ("timed out" if code is None else f"exit {code}") + ")")
        elif not held and code == 0:
            reasons.append(f"{r['test']} passes on the base")
    return reasons


def run_base(project: Project, task: dict, cases: list[dict], directory: Path, record: str,
             usable: list[str]) -> dict:
    """Run each case's linked tests on the base overlay and add `base` to each case. Returns the
    record's `overlay: {base, files, deleted}`. Only cases that passed on the branch run there;
    the rest get a base verdict of fail, as their branch verdict already says why."""
    config = project.config
    held = tasks.held_cases(task)
    base = overlay.base_of(project)
    shared = ""
    changes: list[tuple[str, str]] = []
    if not base:
        shared = f"no merge base with {config.integration}"
    else:
        try:
            changes = overlay.changed_tests(project, base, config.case_tests)
        except WsError as e:
            shared = str(e)
    laid = [path for path, kind in changes if kind != overlay.DELETED]
    info = {"base": base, "files": laid,
            "deleted": [path for path, kind in changes if kind == overlay.DELETED]}
    empty = "no test file changed on the branch"

    def wanted_here(case: dict) -> bool:
        return (case["verdict"] == baseline.PASS and not shared
                and (case["id"] in held or bool(laid)))

    needed = list(dict.fromkeys(t["test"] for case in cases if wanted_here(case)
                                for t in case["tests"] if t["test"] in usable))
    ran: dict[str, dict] = {}
    if needed:
        try:
            with overlay.base_checkout(project, base, changes) as checkout:
                for test in needed:
                    log_path = directory / _log_name(test, f"{record}-base", hashed=True)
                    command = config.case_command.replace("{test}", shlex.quote(test))
                    code, _ = run_command(command, checkout, log_path, config.verify_timeout)
                    ran[test] = {"test": test, "exit": code, "log": str(log_path)}
        except WsError as e:
            shared = str(e)
    for case in cases:
        if case["verdict"] != baseline.PASS:
            reasons = ["not run on the base: it fails on the branch"]
        elif shared:
            reasons = [shared]
        elif case["id"] not in held and not laid:
            reasons = [empty]
        else:
            reasons = _base_verdict([ran[t["test"]] for t in case["tests"]], case["id"] in held)
        case["base"] = {"verdict": baseline.FAIL if reasons else baseline.PASS,
                        "reason": "; ".join(reasons),
                        "tests": [ran[t["test"]] for t in case["tests"] if t["test"] in ran]}
    return info


def _same_links(case: dict, links: dict[str, list[str]]) -> bool:
    return {t["test"] for t in case.get("tests", [])} == set(links.get(case.get("id"), []))


def case_problems(run: dict, task: dict, links: dict[str, list[str]]) -> list[str]:
    """Why this record doesn't show a passing test for every case the task has now, with the
    tests the evidence links now. A record that ran the base (it has `overlay`: a branch record
    under `[cases] tests`) also needs each case to have passed there. A post-merge record never
    has one: on landed work the merge base is HEAD and nothing is laid on top."""
    base = isinstance(run.get("overlay"), dict)
    recorded = {case.get("id"): case for case in run.get("cases", [])}
    problems = []
    for _, case_id, _ in tasks.cases(task):
        case = recorded.get(case_id)
        if case is None:
            problems.append(f"{case_id}: not run")
        elif not _same_links(case, links):
            problems.append(f"{case_id}: its links changed since it ran")
        elif case.get("verdict") != baseline.PASS:
            problems.append(f"{case_id}: {case.get('reason') or 'failed'}")
        elif base and not isinstance(case.get("base"), dict):
            problems.append(f"{case_id}: not run on the base")
        elif base and case["base"].get("verdict") != baseline.PASS:
            problems.append(f"{case_id}: {case['base'].get('reason') or 'failed on the base'}")
    return problems


def load_run(project: Project, ws_id: str, task_id: str, record: str = LATEST) -> dict | None:
    path = runs_dir(project, ws_id, task_id) / f"{record}.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError:
        return None  # an interrupted run: the same as not having verified
    return data if isinstance(data, dict) and isinstance(data.get("results"), list) else None


def verify_task(project: Project, ws: dict, task: dict, keys: list[str] | None = None,
                record: str = LATEST) -> dict:
    """Run the task's verify commands here and write the record. With keys, run only those and
    keep earlier results for the rest if the code hasn't changed since. Cases run only without
    keys; with keys, earlier case results also need unchanged links. Raises WsError if a key
    isn't one this task verifies with, since a result for it would prove nothing."""
    commands = tasks.verify_commands(task, project.config)
    labels = [label for label, _ in commands]
    unknown = [k for k in keys or [] if k not in labels]
    if unknown:
        raise WsError(f"{task['id']} does not verify with {', '.join(unknown)} "
                      f"(it has: {', '.join(labels) or 'nothing'})")
    tree = code_tree(project)
    directory = runs_dir(project, ws["id"], task["id"])
    directory.mkdir(parents=True, exist_ok=True)
    known_record = baseline.load_for(project, project.folder(ws))
    results = []
    for label, command in commands:
        if keys and label not in keys:
            continue
        entry = project.config.baseline_parsers.get(label, {"parser": baseline.EXIT_CODE})
        results.append(run_one(project, label, command, entry,
                               baseline.known_findings(known_record, label), directory, record))
    earlier = load_run(project, ws["id"], task["id"], record) if keys else None
    if earlier and earlier.get("tree") == tree:
        fresh = {r["key"] for r in results}
        results = [r for r in earlier["results"] if r["key"] not in fresh] + results
        results.sort(key=lambda r: labels.index(r["key"]) if r["key"] in labels else len(labels))
    links = case_links(evidence.read_at(project, ws, task["id"], None)) if tasks.cases(task) else {}
    cases: list[dict] = []
    laid: dict | None = None
    if tasks.cases(task) and not keys:
        cases, laid = run_cases(project, task, links, directory, record)
    elif earlier and earlier.get("tree") == tree:
        kept = earlier.get("cases", [])
        if all(_same_links(case, links) for case in kept):
            cases, laid = kept, earlier.get("overlay")
    # The tree is read again: a command that rewrites sources must not vouch for what it changed.
    after = code_tree(project)
    run = {"workstream": ws["id"], "task": task["id"], "tree": tree, "at": now_iso(),
           "branch": gitutil.current_branch(project.root), "results": results,
           "changedTree": bool(tree and after and tree != after)}
    run["missingOutput"] = missing_output(task, labels, results)
    if tasks.cases(task):
        run["cases"] = cases
        if laid is not None:
            run["overlay"] = laid
        if record != LATEST and project.config.case_tests:
            run["branchBase"] = _branch_base(load_run(project, ws["id"], task["id"]))
    run["problems"] = run_problems(run, labels) + case_problems(run, task, links)
    write_json(directory / f"{record}.json", run)
    return run


def _branch_base(branch: dict | None) -> dict[str, str]:
    """{case id: its base verdict} from the branch record, for a post-merge record to carry: it
    never runs the base itself, and what a settled task keeps reads it from here."""
    return {case["id"]: case["base"]["verdict"] for case in (branch or {}).get("cases", [])
            if isinstance(case.get("base"), dict) and case["base"].get("verdict")}


def missing_output(task: dict, labels: list[str], results: list[dict]) -> list[dict]:
    """Each acceptance item's expected literal that no log of this run holds. Waits until every
    key has a result on this tree, as a --key subset hasn't printed everything yet."""
    wanted = tasks.expected_outputs(task)
    current = [r for r in results if r["key"] in labels]
    if not wanted or {r["key"] for r in current} != set(labels):
        return []
    logs = [baseline.strip_ansi(read_log(Path(r["log"]))) for r in current if r.get("log")]
    return [{"item": n, "expect": literal} for n, literal in wanted
            if not any(literal in log for log in logs)]


def _missing_text(miss: dict) -> str:
    return (f"acceptance {miss['item']}: expected output not in the logs: "
            f"{miss['expect'][:LINE_WIDTH]}")


def run_problems(run: dict, labels: list[str]) -> list[str]:
    """Why this record doesn't show every one of these keys passing on one tree."""
    problems = [f"{r['key']}: {r.get('reason') or 'failed'}" for r in run.get("results", [])
                if r.get("verdict") == baseline.FAIL]
    seen = {r.get("key") for r in run.get("results", [])}
    problems += [f"{label}: not run" for label in labels if label not in seen]
    problems += [_missing_text(miss) for miss in run.get("missingOutput", [])]
    if run.get("changedTree"):
        problems.append("the commands changed the code they checked; commit that and verify again")
    return problems


def summary(run: dict, post_merge: str) -> dict:
    """What a settled task keeps in its queue: the log and the command stay out. Each case's
    base verdict comes from its own base run, or for a post-merge record, which never runs the
    base, from the branch record's verdict it carries."""
    results = []
    for r in run.get("results", []):
        entry = {"key": r["key"], "exit": r.get("exit"), "verdict": r.get("verdict")}
        new = r.get("newCount", len(r.get("new", [])))
        if new:
            entry["new"] = new
        if r.get("known"):
            entry["known"] = r["known"]
        results.append(entry)
    kept = {"tree": run.get("tree", ""), "at": run.get("at", ""), "postMerge": post_merge,
            "results": results}
    if run.get("cases"):
        carried = run.get("branchBase") or {}
        kept["cases"] = []
        for case in run["cases"]:
            entry = {"id": case["id"], "tests": [t["test"] for t in case["tests"]],
                     "verdict": case["verdict"]}
            based = (case["base"].get("verdict") if isinstance(case.get("base"), dict)
                     else carried.get(case["id"]))
            if based in (baseline.PASS, baseline.FAIL):
                entry["base"] = based
            kept["cases"].append(entry)
    return kept


def _case_lines(cases: list[dict], tail_lines: int) -> list[str]:
    """One line when all pass, else each failure with the tail of the tests that failed it."""
    if not cases:
        return ["  FAIL cases  not run: verify without --key runs them"]
    failed = [case for case in cases if case["verdict"] != baseline.PASS]
    lines = [f"  {'FAIL' if failed else 'PASS'} cases {len(cases) - len(failed)}/{len(cases)}"]
    shown = set()
    for case in failed[:MAX_NEW_SHOWN]:
        lines.append(f"    {case['id']}: {case['reason']}"[:LINE_WIDTH])
        for test in case["tests"]:
            if test["exit"] == 0 or not test["log"] or test["log"] in shown:
                continue
            shown.add(test["log"])
            lines += [f"    | {line}" for line in tail(Path(test["log"]), tail_lines)]
            lines.append(f"    full log: {test['log']}")
    if len(failed) > MAX_NEW_SHOWN:
        lines.append(f"    ...and {len(failed) - MAX_NEW_SHOWN} more")
    return lines


def _base_lines(run: dict, tail_lines: int) -> list[str]:
    """The base run: one line when every case passed there, else each case that passed on the
    branch but not on the base, with the tail of a test whose exit was the wrong one. Nothing
    when the base didn't run."""
    based = [case for case in run.get("cases", []) if isinstance(case.get("base"), dict)]
    if not based:
        return []
    failed = [case for case in based if case["base"].get("verdict") != baseline.PASS]
    word = "FAIL" if failed else "PASS"
    where = run.get("overlay") or {}
    files = where.get("files") or []
    lines = [f"  {word} base {len(based) - len(failed)}/{len(based)}"
             + (f"  on {where.get('base', '')[:12]}, laid on top: {', '.join(files[:5])}"
                + (f" and {len(files) - 5} more" if len(files) > 5 else "") if files else "")]
    shown = set()
    for case in [c for c in failed if c.get("verdict") == baseline.PASS][:MAX_NEW_SHOWN]:
        lines.append(f"    {case['id']}: {case['base'].get('reason', '')}"[:LINE_WIDTH])
        for test in case["base"].get("tests", []):
            if not test.get("log") or test["log"] in shown:
                continue
            shown.add(test["log"])
            lines += [f"    | {line}" for line in tail(Path(test["log"]), tail_lines)]
            lines.append(f"    full log: {test['log']}")
    return lines


def format_run(run: dict, tail_lines: int) -> list[str]:
    """The lines an agent reads. Every part has a cap, so a failure can't flood its context."""
    results = run["results"]
    lines = [f"{run['task']}: verified at {run['tree'][:12] or '(no tree)'} on {run['branch'] or '?'}"]
    if not results:
        lines.append("  nothing to run: this task has no verify commands")
    for r in results:
        word = {"pass": "PASS", "known-only": "PASS", "fail": "FAIL"}[r["verdict"]]
        detail = f" ({r['reason']})" if r.get("reason") else ""
        lines.append(f"  {word} {r['key']}  {r.get('seconds', 0)}s{detail}")
        if r["verdict"] != baseline.FAIL:
            continue
        new = r.get("new", [])
        for finding in new[:MAX_NEW_SHOWN]:
            lines.append(f"    new: {finding[:LINE_WIDTH]}")
        total = r.get("newCount", len(new))
        if total > MAX_NEW_SHOWN:
            lines.append(f"    ...and {total - MAX_NEW_SHOWN} more")
        if not new and r.get("log"):
            lines += [f"    | {line}" for line in tail(Path(r["log"]), tail_lines)]
        if r.get("log"):
            lines.append(f"    full log: {r['log']}")
    if "cases" in run:
        lines += _case_lines(run["cases"], tail_lines)
        lines += _base_lines(run, tail_lines)
    lines += [f"  FAIL {_missing_text(miss)}" for miss in run.get("missingOutput", [])]
    if run.get("changedTree"):
        lines.append("  warning: the commands changed the code they checked")
    lines.append("OK" if not run["problems"] else f"FAIL: {len(run['problems'])} problem(s)")
    return lines


def record_baseline(project: Project, ws: dict, keys: list[str] | None) -> list[dict]:
    """Run commands on the tree as committed and record what they report.

    Refuses uncommitted code: findings from work in progress would pass as known forever. A
    plan's own files may be uncommitted, since this runs while it is being set up. Returns one
    {key, exit, findings, parser, problem} per command.
    """
    if code_tree(project) != code_tree(project, "HEAD"):
        raise WsError("a baseline is taken on a clean tree; commit or stash code changes first")
    config = project.config
    folder = project.folder(ws)
    queue = tasks.load(project.tasks_path(ws), config)["tasks"]
    chosen = keys or baseline.keys_to_record(config, queue)
    unknown = [k for k in chosen if k not in config.commands]
    if unknown:
        raise WsError(f"not in [commands]: {', '.join(unknown)}")
    directory = runs_dir(project, ws["id"], "_baseline")
    directory.mkdir(parents=True, exist_ok=True)
    report, recorded = [], {}
    for key in chosen:
        entry = config.baseline_parsers.get(key, {"parser": baseline.EXIT_CODE})
        log_path = directory / _log_name(key, "baseline")
        started = time.time()
        code, seconds = run_command(config.commands[key], project.root, log_path,
                                    config.verify_timeout)
        found, problem = baseline.read_findings(entry, read_log(log_path), project.root, started)
        recorded[key] = {"parser": entry["parser"], "command": config.commands[key], "exit": code,
                         "findings": sorted(found or [])}
        report.append({"key": key, "exit": code, "seconds": seconds, "parser": entry["parser"],
                       "findings": len(found or []), "problem": problem, "log": str(log_path)})
    baseline.write(project, folder, recorded)
    return report
