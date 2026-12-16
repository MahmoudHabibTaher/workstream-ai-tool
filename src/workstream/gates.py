"""What must be true before a task lands. Each gate replaces a line of prose an agent had to
remember: a rule the CLI can check doesn't need to be in anyone's context.

Each is {name, ok, detail, blocking}. A warning shows up but doesn't stop the merge. Reads only.
"""

from __future__ import annotations

from fnmatch import fnmatch

from workstream import decisions, epics, evidence, gitutil, tasks, verify
from workstream.config import Config
from workstream.project import Project


def gate(name: str, ok: bool, detail: str = "", blocking: bool = True) -> dict:
    return {"name": name, "ok": ok, "detail": detail, "blocking": blocking}


def blockers(failed: list[dict]) -> list[dict]:
    return [g for g in failed if not g["ok"] and g["blocking"]]


def changed_paths(project: Project, rev: str) -> list[str]:
    """What this revision would bring to the integration branch: everything since they last
    shared a commit. That leaves out the claim commit, which is already there."""
    proc = gitutil.run(project.root, "diff", "--name-only", "--no-renames",
                       f"{project.config.integration}...{rev}", "--")
    return proc.stdout.splitlines() if proc.returncode == 0 else []


FAST_FORWARD_NOTE = "only its last commit is checked if it landed as a fast-forward of several"


def landed_paths(project: Project, rev: str) -> tuple[list[str], str]:
    """(paths, note) for a commit already on the integration branch, where `changed_paths` sees
    nothing. A merge brings what its second parent added since the two last shared a commit, so
    only the branch's own change counts. Any other commit brings its diff from its parent: if it
    was one of several fast-forwarded at once, only the last is seen, and the note says so rather
    than guess a base."""
    root = project.root
    parents = gitutil.run(root, "rev-list", "--parents", "-n", "1", rev).stdout.split()[1:]
    if len(parents) >= 2:
        argv, note = ["diff", f"{parents[0]}...{parents[1]}"], ""
    elif parents:
        argv, note = ["diff", parents[0], rev], FAST_FORWARD_NOTE
    else:
        argv, note = ["diff-tree", "-r", "--root", "--no-commit-id", rev], FAST_FORWARD_NOTE
    proc = gitutil.run(root, *argv[:1], "--name-only", "--no-renames", *argv[1:], "--")
    return (proc.stdout.splitlines() if proc.returncode == 0 else []), note


def tracking_violations(paths: list[str], registry_rel: str, folders: list[str],
                        own_evidence: str, epics_rel: str = "") -> list[str]:
    """Paths a worker may not write: the registry, any workstream's tracking files and, given
    `epics_rel`, the epics folder. Its own evidence file is the one exception, and the only way a
    worker reports anything."""
    guarded = [*folders, *([epics_rel] if epics_rel else [])]
    bad = []
    for path in paths:
        if path == own_evidence:
            continue
        if path == registry_rel or any(path.startswith(folder + "/") for folder in guarded):
            bad.append(path)
    return bad


def epics_rel(project: Project) -> str:
    """The epics folder as a path from the root, as the tracking gates compare it."""
    return project.rel(epics.folder(project))


def is_ticket(ws: dict) -> bool:
    """A task on a decide map: resolved by a recorded decision, not by verify commands."""
    return ws.get("tier") == tasks.DECIDE_TIER


def out_of_scope(paths: list[str], files: list[str], docs: list[str],
                 own_evidence: str, *, evidence_only: bool = False) -> list[str]:
    """Changed paths the task never named. Entries may be a path, a folder or a glob. Empty
    `files` means no check, whatever `docs` lists: docs alone don't describe the expected diff.
    With `evidence_only` (a ticket), `docs` never widen it and empty `files` means only the
    evidence may change."""
    if evidence_only:
        docs = []
    elif not files:
        return []
    def named(path: str) -> bool:
        return any(path == f or path.startswith(f.rstrip("/") + "/") or fnmatch(path, f)
                   for f in [*files, *docs])
    return [p for p in paths if p != own_evidence and not named(p)]


def _scope_gate(task: dict, extra: list[str], config: Config, note: str = "",
                ticket: bool = False) -> dict:
    """Warns by default. Under `[gates] scope = "block"` it stops the landing, and a task with
    no `files` fails it, since `out_of_scope` can't check a list that isn't there. A ticket's
    scope always blocks, and its empty `files` is a list: evidence only."""
    if ticket:
        detail = f"files outside the ticket's list: {', '.join(extra[:8])}" if extra else ""
        return gate("the diff stays within the task's files", not extra, _noted(detail, note))
    block = config.scope_gate == "block"
    if block and not task.get("files"):
        return gate("the diff stays within the task's files", False,
                    "the task lists no files, which [gates] scope = \"block\" needs")
    detail = f"files outside the task's list: {', '.join(extra[:8])}" if extra else ""
    return gate("the diff stays within the task's files", not extra, _noted(detail, note),
                blocking=block)


def _noted(detail: str, note: str) -> str:
    return f"{detail} ({note})" if detail and note else detail or note


def _kind_gate(task: dict, config: Config, ticket: bool = False) -> dict:
    """Validation adequacy once more, at the point it matters: `verify` can change after seed.
    A ticket's kind is a ticket type, resolved by a decision, so adequacy doesn't apply."""
    if ticket:
        return gate("the task verifies with what its kind requires", True,
                    "a ticket has no verify commands", blocking=False)
    needed = [k for k in config.adequacy.get(task.get("kind") or "", []) if k in config.commands]
    missing = [k for k in needed if k not in task.get("verify", [])]
    return gate("the task verifies with what its kind requires", not missing,
                f"kind {task.get('kind')!r} needs {', '.join(missing)}" if missing else "")


def verification_gates(project: Project, ws: dict, task: dict, trees: set[str],
                       text: str | None) -> list[dict]:
    """A record exists, every key passed, it was taken on code this revision holds, and every
    case passed with the tests this evidence text links. A ticket has none to run."""
    if is_ticket(ws):
        return [gate("verify commands passed", True, "a ticket has no verify commands",
                     blocking=False)]
    labels = [label for label, _ in tasks.verify_commands(task, project.config)]
    if not labels:
        if project.config.verify_gate == "block":
            return [gate("verify commands passed", False,
                         "this task has none, which [gates] verify = \"block\" needs")]
        return [gate("verify commands passed", True, "this task has none", blocking=False)]
    run = verify.load_run(project, ws["id"], task["id"])
    if run is None:
        return [gate("verify commands passed", False, f"never run: `ws verify {task['id']}`")]
    problems = verify.run_problems(run, labels)
    out = [gate("verify commands passed", not problems, "; ".join(problems))]
    same = bool(run.get("tree")) and run["tree"] in trees
    out.append(gate("the verified code is what would land", same,
                    "" if same else f"code changed since: `ws verify {task['id']}` on the branch"))
    if tasks.cases(task):
        unproven = verify.case_problems(run, task, verify.case_links(text),
                                         base=bool(project.config.case_tests))
        out.append(gate("every acceptance case has a passing test", not unproven,
                        f"{'; '.join(unproven)} (`ws verify {task['id']}`)" if unproven else ""))
    return out


def decision_gate(text: str | None) -> dict:
    """A ticket lands only on a decision: at least one proposal not left open. A blocked
    ticket reports its reason instead, so it needs none."""
    parsed = evidence.parse(text) if text else None
    if parsed and parsed["status"] == evidence.BLOCKED:
        return gate("the ticket records a decision", True, "blocked", blocking=False)
    proposals = parsed["proposals"] if parsed else []
    closed = [p for p in proposals if not decisions.is_open(p["body"])]
    detail = "" if closed else (
        "the ticket records no decision: only open ones (ending **Open.**)" if proposals else
        "the ticket records no decision: write the answer as `### P1: ...` under "
        "Proposed decisions")
    return gate("the ticket records a decision", bool(closed), detail)


def settle_gates(project: Project, ws: dict, task: dict, rev: str, *, text: str | None,
                 merged: bool, folders: list[str]) -> list[dict]:
    """The gates for landing this done task from rev. `merged` means rev is already on the
    integration branch: the diff gates then read what that commit brought (`landed_paths`), and
    "the branch has commits" is left out, since a landed commit holds work by definition."""
    config = project.config
    root = project.root
    out = []
    still_open = [b for b in task.get("blockedBy", [])
                  if _status_of(project, ws, b) not in ("done", "deferred")]
    out.append(gate("what it builds on has landed", not still_open, ", ".join(still_open)))
    evidence_problems = evidence.problems(text, task)
    out.append(gate("the evidence is complete", not evidence_problems,
                    "; ".join(evidence_problems)))
    ticket = is_ticket(ws)
    if ticket:
        out.append(decision_gate(text))
    out.append(_kind_gate(task, config, ticket))
    trees = {verify.code_tree(project, rev)}
    if merged:
        # It landed already, so what was verified may be the branch, or this checkout since.
        trees.add(verify.code_tree(project))
        branch = task.get("branch") or config.branch_for(task["id"])
        if gitutil.branch_exists(root, branch):
            trees.add(verify.code_tree(project, branch))
    trees.discard("")
    out += verification_gates(project, ws, task, trees, text)
    if merged:
        paths, note = landed_paths(project, rev)
    else:
        base = gitutil.run(root, "merge-base", config.integration, rev).stdout.strip()
        ahead = bool(base) and gitutil.rev_parse(root, f"{rev}^{{commit}}") != base
        out.append(gate("the branch has commits", ahead, f"{rev} adds nothing"))
        paths, note = changed_paths(project, rev), ""
    own = project.rel(evidence.path_for(project, ws, task["id"]))
    bad = tracking_violations(paths, project.rel(project.registry_path), folders, own,
                              epics_rel(project))
    out.append(gate("the branch leaves tracking files alone", not bad,
                    _noted(", ".join(bad[:8]), note)))
    extra = out_of_scope(paths, task.get("files", []), task.get("docs", []), own,
                         evidence_only=ticket)
    out.append(_scope_gate(task, extra, config, note, ticket))
    return out


def _status_of(project: Project, ws: dict, task_id: str) -> str:
    data = tasks.load(project.tasks_path(ws), project.config)
    return next((t["status"] for t in data["tasks"] if t["id"] == task_id), "unknown")


def ready_gates(project: Project, ws: dict, task: dict, folders: list[str]) -> list[dict]:
    """A worker's own check before reporting, from wherever it works: what settling will ask,
    in time to fix it. Reads the working tree rather than a revision."""
    own = project.rel(evidence.path_for(project, ws, task["id"]))
    text = evidence.read_at(project, ws, task["id"], None)
    problems = evidence.problems(text, task)
    out = [gate("the evidence is complete", not problems, "; ".join(problems))]
    ticket = is_ticket(ws)
    if ticket:
        out.append(decision_gate(text))
    tree = verify.code_tree(project)
    out += verification_gates(project, ws, task, {tree} - {""}, text)
    dirty = gitutil.run(project.root, "status", "--porcelain").stdout.splitlines()
    out.append(gate("everything is committed", not dirty, ", ".join(d[3:] for d in dirty[:8])))
    paths = changed_paths(project, "HEAD") + [d[3:] for d in dirty]
    bad = tracking_violations(paths, project.rel(project.registry_path), folders, own,
                              epics_rel(project))
    out.append(gate("tracking files are untouched", not bad, ", ".join(sorted(set(bad))[:8])))
    extra = out_of_scope(sorted(set(paths)), task.get("files", []), task.get("docs", []), own,
                         evidence_only=ticket)
    out.append(_scope_gate(task, extra, project.config, ticket=ticket))
    return out
