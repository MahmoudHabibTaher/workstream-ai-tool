"""The read model: one JSON document every UI draws from. Everything here reads.

- git_facts(project, rows): the only impure part. Read-only git calls; never raises, a git
  failure comes back as {"error": "..."}.
- health_findings(project, registry, queues, facts, now, stale_hours): pure apart from the
  config it is handed. Every finding carries the `actions` the guarded writer (`ws act`)
  would accept right now, so a UI renders what the snapshot allows and decides nothing.
- build_snapshot(project, ws_id, ...): reads the tree and assembles the rest.
"""

from __future__ import annotations

import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

from workstream import baseline, epics, graph, registry, tasks
from workstream.config import Config
from workstream.errors import WsError
from workstream.fsutil import sha256
from workstream.project import TASKS_NAME, Project

SNAPSHOT_VERSION = 1
DEFAULT_STALE_HOURS = 24
# The narrative files a workstream folder may carry, by the key the snapshot names them with.
NARRATIVE_FILES = {
    "plan": "PLAN.md",
    "progress": "PROGRESS.md",
    "decisions": "DECISIONS.md",
    "handoff": "session_handoff.md",
}
# The registry status each `ws act` action may start from; None means any. `act` reads this
# table, and each registry row's `actions` is drawn from it, so there is one copy of the rule.
ACTION_STATUSES = {"pause": ("planned", "active"), "resume": ("paused",), "unclaim": None,
                   "sync": None}
# The status writes a registry row offers. `unclaim` is a task's, and `sync` is offered only
# when the recorded progress is stale.
ROW_ACTIONS = ("pause", "resume")
# What each launch hands to an agent, with `{ws}` for the workstream's id and, for run-task,
# `{task}` for the task it pins. The row kinds are the same texts as promptText in
# assets/web/logic.js, held equal by a test until those copies go. Abandon's prompt stops at
# ": ", and the UI appends the reason it asks for.
LAUNCH_PROMPTS = {
    "run": "Use the ws-run skill to run workstream {ws}.",
    "coordinate": "Use the ws-coordinate skill on workstream {ws}.",
    "close": "Use the ws-coordinate skill to close workstream {ws}.",
    "abandon": "Use the ws-coordinate skill to abandon workstream {ws}: ",
    "run-task": "Use the ws-run skill to run only task {task} of workstream {ws}.",
}
# The launches a registry row offers, in order. run-task pins a task, so a task offers it, not
# a row.
ROW_LAUNCHES = ("run", "coordinate", "close", "abandon")
# The launches that ask the person something first, by the field they ask for.
LAUNCH_ASKS = {"abandon": "reason"}
# The statuses whose rows offer no launches.
CLOSED_STATUSES = ("done", "abandoned")


# --- git ----------------------------------------------------------------------------------


def _git(repo_root: Path, *argv: str) -> str:
    return subprocess.run(
        ["git", *argv], cwd=repo_root, capture_output=True, text=True, check=True
    ).stdout


def parse_worktrees(porcelain: str) -> list[dict]:
    """`git worktree list --porcelain` as [{path, head, branch, main}]; branch is the short
    name, or None when detached. The first entry is the main worktree."""
    worktrees: list[dict] = []
    for block in porcelain.strip().split("\n\n"):
        fields = {}
        for line in block.splitlines():
            key, _, value = line.partition(" ")
            fields[key] = value
        if "worktree" not in fields:
            continue
        branch = fields.get("branch")
        worktrees.append({
            "path": fields["worktree"],
            "head": fields.get("HEAD"),
            "branch": branch.removeprefix("refs/heads/") if branch else None,
            "main": not worktrees,
        })
    return worktrees


def parse_status_paths(porcelain: str) -> list[str]:
    """The paths in `git status --porcelain` output; a rename gives its new path."""
    paths = []
    for line in porcelain.splitlines():
        if len(line) > 3:
            paths.append(line[3:].split(" -> ")[-1].strip('"'))
    return paths


def tracking_paths(project: Project, rows: list[dict]) -> list[str]:
    """What counts as tracking state: the registry, each workstream's folder, and the epics
    folder, which `ws epic` and `ws close` write."""
    paths = [project.rel(project.registry_path)]
    paths += [project.rel(project.folder(w)) for w in rows if w.get("id")]
    paths.append(project.rel(epics.folder(project)))
    return paths


def git_facts(project: Project, rows: list[dict]) -> dict:
    """{branch, taskBranches, worktrees, dirtyTracking} for the checkout.

    Never raises: a missing git, a path that isn't a repo or a failing command comes back
    as {"error": "<what failed>"}.
    """
    root = project.root
    try:
        branch = _git(root, "rev-parse", "--abbrev-ref", "HEAD").strip()
        branches = _git(root, "branch", "--list", project.config.task_branch_glob(),
                        "--format=%(refname:short)")
        worktrees = _git(root, "worktree", "list", "--porcelain")
        status = _git(root, "status", "--porcelain", "--", *tracking_paths(project, rows))
    except subprocess.CalledProcessError as e:
        detail = (e.stderr or "").strip().splitlines()
        return {"error": f"{' '.join(e.cmd)}: {detail[-1] if detail else f'exit {e.returncode}'}"}
    except (OSError, ValueError) as e:
        return {"error": f"git: {e}"}
    return {
        "branch": branch,
        "taskBranches": [b for b in branches.splitlines() if b],
        "worktrees": parse_worktrees(worktrees),
        "dirtyTracking": parse_status_paths(status),
    }


# --- health -------------------------------------------------------------------------------


def parse_time(value: object) -> datetime | None:
    """An ISO timestamp (`claim` writes ...Z) as an aware datetime; None if unreadable."""
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def tracking_owner(path: str, registry_rel: str, folders: dict[str, str]) -> str | None:
    """The workstream a dirty path is a tracking file of: "" for the registry itself, the
    id for a file inside a registered folder, None for anything else."""
    path = path.rstrip("/")
    if path == registry_rel:
        return ""
    for ws_id, folder in folders.items():
        if path == folder or path.startswith(folder + "/"):
            return ws_id
    return None


def folders_by_id(project: Project, rows: list[dict]) -> dict[str, str]:
    return {w["id"]: project.rel(project.folder(w)) for w in rows if w.get("id")}


def finding(kind: str, level: str, ws: str | None, task: str | None, message: str,
            actions: list[dict] | None = None) -> dict:
    return {"kind": kind, "level": level, "workstream": ws, "task": task, "message": message,
            "actions": actions or []}


class _Context:
    """What every finding rule needs, worked out once from the inputs."""

    def __init__(self, project: Project, reg: dict, queues: dict, facts: dict) -> None:
        self.project = project
        self.rows = reg.get("workstreams", [])
        self.status = {w.get("id"): w.get("status") for w in self.rows}
        self.queues = queues
        self.facts = facts
        self.git_ok = "error" not in facts
        registry_rel = project.rel(project.registry_path)
        folders = folders_by_id(project, self.rows)
        self.owner = lambda p: tracking_owner(p, registry_rel, folders)
        dirty = facts.get("dirtyTracking", []) if self.git_ok else []
        self.dirty = [p for p in dirty if self.owner(p) is not None]
        self.dirty_owners = {self.owner(p) for p in self.dirty}
        self.on_integration = facts.get("branch") == project.config.integration
        self.live_branches = {w["branch"] for w in facts.get("worktrees", []) if w.get("branch")}

    def tasks(self, statuses: tuple[str, ...] | None = None):
        """(workstream id, task) over every queue, optionally filtered by status."""
        for ws_id, queue in self.queues.items():
            for t in queue.get("tasks", []):
                if statuses is None or t.get("status") in statuses:
                    yield ws_id, t

    def can_write(self, ws_id: str) -> bool:
        """`ws act`'s shared refusals: on the integration branch, and neither the registry
        nor this workstream's tracking files dirty."""
        return (self.git_ok and self.on_integration
                and "" not in self.dirty_owners and ws_id not in self.dirty_owners)


def _invalid(ctx: _Context) -> list[dict]:
    out = []
    for ws_id, queue in ctx.queues.items():
        out += [finding("invalid", "error", ws_id, None, e) for e in queue.get("errors", [])]
        out += [finding("invalid", "warning", ws_id, None, w) for w in queue.get("warnings", [])]
    return out


def _stale_claims(ctx: _Context, now: datetime, stale_hours: float) -> list[dict]:
    out = []
    for ws_id, t in ctx.tasks(("in-progress",)):
        started = parse_time(t.get("startedAt"))
        if started is None or now - started < timedelta(hours=stale_hours):
            continue
        age = int((now - started).total_seconds() // 3600)
        branch = t.get("branch")
        live = bool(branch) and branch in ctx.live_branches
        actions = []
        if ctx.can_write(ws_id) and not live:
            actions.append({"action": "unclaim", "workstream": ws_id, "task": t["id"]})
        note = f"; a worktree has {branch} checked out" if live else ""
        out.append(finding(
            "stale-claim", "warning", ws_id, t["id"],
            f"{t['id']} in progress for {age}h (claimed by {t.get('claimedBy') or '-'}){note}",
            actions,
        ))
    return out


def _orphan_branches(ctx: _Context) -> list[dict]:
    if not ctx.git_ok:
        return []
    open_named = {t.get("branch") for _, t in ctx.tasks(tasks.OPEN_STATUSES)}
    done_named = {t.get("branch"): (w, t["id"]) for w, t in ctx.tasks(("done",))}
    out = []
    for branch in ctx.facts.get("taskBranches", []):
        if branch in open_named:
            continue
        ws_id, task = done_named.get(branch, (None, None))
        why = f"its task {task} is done" if task else "no open task names it"
        out.append(finding("orphan-branch", "warning", ws_id, task, f"branch {branch}: {why}"))
    return out


def _orphan_worktrees(ctx: _Context) -> list[dict]:
    if not ctx.git_ok:
        return []
    claimed = {t.get("branch") for _, t in ctx.tasks(("in-progress",))}
    here = ctx.project.root.resolve()  # a project can itself be run from a linked checkout
    out = []
    for wt in ctx.facts.get("worktrees", []):
        if (wt.get("main") or Path(wt["path"]).resolve() == here
                or (wt.get("branch") and wt["branch"] in claimed)):
            continue
        on = wt.get("branch") or "a detached HEAD"
        out.append(finding("orphan-worktree", "warning", None, None,
                           f"worktree {wt['path']} on {on}: no in-progress task's branch"))
    return out


def _missing_evidence(ctx: _Context) -> list[dict]:
    out = []
    for ws_id, t in ctx.tasks(("done",)):
        if ctx.status.get(ws_id) not in registry.OPEN_STATUSES:
            continue
        if t["id"] not in ctx.queues[ws_id].get("evidence", []):
            out.append(finding("missing-evidence", "warning", ws_id, t["id"],
                               f"{t['id']} is done but has no evidence/{t['id']}.md"))
    return out


def _checkout(ctx: _Context) -> list[dict]:
    if not ctx.git_ok:
        return []
    out = []
    if not ctx.on_integration:
        out.append(finding(
            "wrong-branch", "warning", None, None,
            f"the checkout is on {ctx.facts.get('branch')}, not "
            f"{ctx.project.config.integration}; UI writes are disabled",
        ))
    for owner in sorted(ctx.dirty_owners):
        paths = [p for p in ctx.dirty if ctx.owner(p) == owner]
        out.append(finding(
            "dirty-tracking", "warning", owner or None, None,
            f"uncommitted tracking paths (an orchestrator may be mid-step): {', '.join(paths)}",
        ))
    return out


def health_findings(project: Project, reg: dict, queues: dict, facts: dict, now: datetime,
                    stale_hours: float = DEFAULT_STALE_HOURS) -> list[dict]:
    """Every health finding, errors before warnings.

    reg is the parsed registry; queues maps a workstream id to {"tasks": [...], "evidence":
    [task ids with an evidence file], "errors": [...], "warnings": [...]}; facts is
    git_facts' result. Git-based kinds are skipped when facts carries an error. Each finding
    is {kind, level, workstream, task, message, actions}; `unclaim` is offered on a stale
    claim only on the integration branch, with clean tracking paths, and when no worktree
    has the task's branch checked out.
    """
    ctx = _Context(project, reg, queues, facts)
    found = (_invalid(ctx) + _stale_claims(ctx, now, stale_hours) + _orphan_branches(ctx)
             + _orphan_worktrees(ctx) + _missing_evidence(ctx) + _checkout(ctx))
    return sorted(found, key=lambda f: f["level"] != "error")


# --- the read model -----------------------------------------------------------------------


def _read_queue(project: Project, ws: dict, ids: set[str]) -> tuple[dict, str | None]:
    """One workstream's queue entry for health_findings, and its queue file's sha256."""
    errors, warnings = registry.validate_entry(project, ws, ids)
    # A files path a task has yet to create is the normal state of a planned task, not a
    # health problem; `validate` still prints it.
    warnings = [w for w in warnings if not w.endswith(tasks.MISSING_FILES_SUFFIX)]
    folder = project.folder(ws)
    path = folder / TASKS_NAME
    entry = {"tasks": [], "evidence": [], "errors": errors, "warnings": warnings, "scope": None}
    if not path.exists():
        return entry, None
    raw = path.read_bytes()
    try:
        queue = tasks.read_raw(path)
    except WsError:  # validate_entry already reported it
        return entry, sha256(raw)
    entry["scope"] = scope_facts(queue.get("scope"))
    # validate_entry reports a malformed task; the read model still draws the others.
    entry["tasks"] = [tasks.normalize_task(t, project.config) for t in queue["tasks"]
                      if tasks.is_queueable(t)]
    evidence = folder / "evidence"
    entry["evidence"] = sorted(p.stem for p in evidence.glob("*.md")) if evidence.is_dir() else []
    return entry, sha256(raw)


def scope_facts(scope: object) -> dict | None:
    """The queue's scope with only its well-typed fields, or None when it has none."""
    if not isinstance(scope, dict):
        return None
    found = {}
    for key in ("inScope", "outOfScope"):
        value = scope.get(key)
        if isinstance(value, list) and all(isinstance(v, str) for v in value):
            found[key] = value
    if isinstance(scope.get("rule"), str):
        found["rule"] = scope["rule"]
    return found


def task_graph_facts(task_list: list[dict]) -> dict[str, dict]:
    """id -> {unblocks, waitingOn}: the tasks naming it in blockedBy, in queue order (what
    `ws show` prints as "unblocks"), and its blockedBy ids not yet done, which is what keeps
    graph.actionable from picking it."""
    blocked_by = graph.blocked_by_graph(task_list)
    done = {t["id"] for t in task_list if t.get("status") == "done"}
    return {tid: {"unblocks": [other for other, blockers in blocked_by.items() if tid in blockers],
                  "waitingOn": [b for b in blockers if b not in done]}
            for tid, blockers in blocked_by.items()}


def _baseline_key(key: str, entry: object, source: str, record: dict) -> dict:
    entry = entry if isinstance(entry, dict) else {}
    findings = entry.get("findings")
    exit_code = entry.get("exit")

    def text(value: object) -> str | None:
        return value if isinstance(value, str) else None

    return {"key": key, "source": source, "parser": text(entry.get("parser")),
            "command": text(entry.get("command")),
            "exit": exit_code if isinstance(exit_code, int) and not isinstance(exit_code, bool)
            else None,
            "findings": len(findings) if isinstance(findings, list) else 0,
            "recordedAt": text(record.get("recordedAt")), "commit": text(record.get("commit"))}


def baseline_facts(project: Project, folder: Path) -> dict:
    """What `ws verify` judges this workstream against, one entry per key in key order: the
    project's record (`ws init`) with the workstream's own (`ws baseline record`) taking over,
    as baseline.load_for merges them. `findings` is how many are known. A record that can't be
    read is named in `errors` and the other still draws."""
    keys: dict[str, dict] = {}
    errors = []
    for source, where in (("project", baseline.project_folder(project)), ("workstream", folder)):
        try:
            record = baseline.load(where)
        except WsError as e:
            errors.append(str(e))
            continue
        for key, entry in record["keys"].items():
            if isinstance(key, str):
                keys[key] = _baseline_key(key, entry, source, record)
    return {"keys": [keys[k] for k in sorted(keys)], "errors": errors}


def _paths(folder: Path, tasks_file: Path, task_list: list[dict]) -> dict:
    paths = {key: str(folder / name) for key, name in NARRATIVE_FILES.items()
             if (folder / name).exists()}
    if tasks_file.exists():
        paths["tasks"] = str(tasks_file)
    paths["evidence"] = {t["id"]: str(folder / "evidence" / f"{t['id']}.md") for t in task_list
                         if (folder / "evidence" / f"{t['id']}.md").exists()}
    return paths


def _for_display(task: dict, config: Config) -> dict:
    """A task with what a UI can't work out for itself: a verify key's command needs the config,
    and an acceptance item may be typed."""
    return {**task,
            "verifyCommands": [{"label": label, "command": command}
                               for label, command in tasks.verify_commands(task, config)],
            "acceptanceText": [tasks.acceptance_text(a) for a in task.get("acceptance", [])]}


def watch_paths(project: Project, ws: dict | None) -> list[str]:
    """The files whose change should make a UI read the snapshot again."""
    paths = [project.registry_path, epics.index_path(project)]
    if ws is not None:
        folder = project.folder(ws)
        paths += [project.tasks_path(ws), folder / NARRATIVE_FILES["handoff"],
                  folder / NARRATIVE_FILES["progress"]]
    return [str(p) for p in paths]


def row_actions(status: object, progress_stale: bool) -> list[str]:
    """The status writes `ws act` would accept for a row now, from ACTION_STATUSES."""
    found = [a for a in ROW_ACTIONS
             if ACTION_STATUSES[a] is None or status in ACTION_STATUSES[a]]
    return found + (["sync"] if progress_stale else [])


def row_launches(ws_id: object, status: object) -> list[dict]:
    """The launches an open row offers, as {kind, prompt} and abandon's `ask`, in the order
    run, coordinate, close, abandon. A done or abandoned row offers none."""
    if status in CLOSED_STATUSES:
        return []
    return [{"kind": kind, "prompt": LAUNCH_PROMPTS[kind].format(ws=ws_id),
             **({"ask": LAUNCH_ASKS[kind]} if kind in LAUNCH_ASKS else {})}
            for kind in ROW_LAUNCHES]


def git_refresh(root: Path) -> list[dict]:
    """Git's own files whose change alters what a view shows: the branch, the index, every
    branch, and the linked checkouts. Empty outside a repository."""
    try:
        git_dir = Path(_git(root, "rev-parse", "--absolute-git-dir").strip())
        common = Path(root, _git(root, "rev-parse", "--git-common-dir").strip()).resolve()
    except (OSError, subprocess.CalledProcessError):
        return []
    return [{"path": str(git_dir / "HEAD"), "recursive": False},
            {"path": str(git_dir / "index"), "recursive": False},
            {"path": str(common / "packed-refs"), "recursive": False},
            {"path": str(common / "refs" / "heads"), "recursive": True},
            {"path": str(common / "worktrees"), "recursive": True}]


def refresh_paths(project: Project, rows: list[dict], git: list[dict]) -> list[dict]:
    """Every path whose change alters a view, as {path, recursive}: the registry, each
    workstream folder (its queue, narrative files and evidence), the epics folder (its index
    and specs, named even before it exists), and `git`, which is git_refresh's answer. A row
    whose folder can't be resolved is left out."""
    found = [{"path": str(project.registry_path), "recursive": False},
             {"path": str(epics.folder(project)), "recursive": True}]
    for ws in rows:
        if not ws.get("id"):
            continue
        try:
            folder = project.folder(ws)
        except WsError:
            continue
        found.append({"path": str(folder), "recursive": True})
    return found + git


def _epic_row(stored: dict, shown: str | None, workstreams: list[str]) -> dict:
    """A stored index row as the snapshot carries it: its stored keys, the shown status in
    `status`, the stored one in `storedStatus`, and the ids of the rows linked to it."""
    out = {k: stored[k] for k in epics.ROW_KEYS if k in stored and k != "status"}
    return {**out, "status": shown, "storedStatus": stored.get("status"),
            "workstreams": workstreams}


def epics_facts(project: Project, rows: list[dict]) -> tuple[list[dict], str, str | None]:
    """The epics index for the read model, its file's sha256 ("" with no index), and an error
    when the index can't be read (then the list is empty). Status is `epics.derived`'s shown
    status; each epic and feature lists the workstream ids whose rows link to it."""
    path = epics.index_path(project)
    if not path.exists():
        return [], "", None
    revision = sha256(path.read_bytes())
    try:
        index = epics.load(project)
    except WsError as e:
        return [], revision, str(e)
    shown = epics.derived(index, rows)
    by_id = {w.get("id"): w for w in rows}

    def offers(ref: str, linked_ids: list[str], *, feature: bool) -> dict:
        # What a surface may offer on this row, from the rules the writes themselves apply.
        epic_id, feature_id = epics.parse_ref(ref)
        removed_epics = [] if feature else [epic_id]
        unlinkable = [w for w in linked_ids
                      if registry.unlink_refusal(project, by_id[w], removed_epics) is None]
        return {"spec": project.rel(epics.spec_path(project, epic_id, feature_id)),
                "statusChoices": epics.status_choices(index, rows, ref),
                "linkable": [w.get("id") for w in rows if w.get("id") not in linked_ids],
                "unlinkable": unlinkable}

    out = []
    for epic in index["epics"]:
        features = []
        for f in epic["features"]:
            ref = f"{epic['id']}/{f['id']}"
            linked_ids = epics.linked(rows, epic["id"], f["id"])
            implemented = [{"workstream": w["id"], "commit": w["closed"].get("commit")}
                           for w in epics.implemented_by(rows, ref)]
            features.append({**_epic_row(f, shown[ref], linked_ids), "ref": ref,
                             **offers(ref, linked_ids, feature=True),
                             "implementedBy": implemented})
        linked_ids = epics.linked(rows, epic["id"])
        out.append({**_epic_row(epic, shown[epic["id"]], linked_ids), "features": features,
                    **offers(epic["id"], linked_ids, feature=False)})
    return out, revision, None


def build_snapshot(project: Project, ws_id: str | None = None,
                   stale_hours: float = DEFAULT_STALE_HOURS,
                   now: datetime | None = None) -> dict:
    """The whole read model. Raises WsError for an unknown ws_id. With ws_id it adds that
    workstream's tasks (each with its unblocks and waitingOn), wave, scope, baseline and
    narrative paths."""
    reg = registry.load(project)
    registry_raw = project.registry_path.read_bytes()
    rows = reg["workstreams"]
    ids = {w.get("id") for w in rows}
    if ws_id is not None and ws_id not in ids:
        raise WsError(f"no workstream with id {ws_id!r}")

    queues: dict[str, dict] = {}
    task_revisions: dict[str, str] = {}
    for ws in rows:
        entry, revision = _read_queue(project, ws, ids)
        queues[ws["id"]] = entry
        if revision:
            task_revisions[ws["id"]] = revision

    def live_progress(ws: dict) -> dict:
        # A pruned workstream has no queue left, so its recorded count is the record.
        if project.tasks_path(ws).exists():
            return registry.count_progress(queues[ws["id"]]["tasks"])
        return ws.get("progress") or registry.count_progress([])

    def row(ws: dict) -> dict:
        progress = live_progress(ws)
        stale = ws.get("progress") != progress
        return {**ws, "progress": progress, "progressStale": stale,
                "actions": row_actions(ws.get("status"), stale),
                "launches": row_launches(ws.get("id"), ws.get("status"))}

    facts = git_facts(project, rows)
    epic_rows, epics_revision, epics_error = epics_facts(project, rows)
    snapshot = {
        "snapshotVersion": SNAPSHOT_VERSION,
        "repoRoot": str(project.root),
        "integrationBranch": project.config.integration,
        "registry": [row(ws) for ws in rows],
        "epics": epic_rows,
        "revisions": {"registry": sha256(registry_raw), "tasks": task_revisions,
                      "epics": epics_revision},
        "idRule": {"pattern": registry.ID_RE.pattern, "text": epics.ID_RULE},
        "watch": watch_paths(project, None),
        "refresh": refresh_paths(project, rows, git_refresh(project.root)),
    }
    if ws_id is not None:
        task_list = sorted(queues[ws_id]["tasks"], key=lambda t: t["priority"])
        ws = next(w for w in rows if w["id"] == ws_id)
        facts_by_id = task_graph_facts(task_list)
        snapshot.update(tasks=[{**_for_display(t, project.config), **facts_by_id[t["id"]]}
                               for t in task_list],
                        wave=graph.compute_wave(task_list),
                        scope=queues[ws_id]["scope"],
                        baseline=baseline_facts(project, project.folder(ws)),
                        paths=_paths(project.folder(ws), project.tasks_path(ws), task_list), watch=watch_paths(project, ws))
    now = now or datetime.now(timezone.utc)
    health = health_findings(project, reg, queues, facts, now, stale_hours)
    if epics_error:
        # An unreadable index is a finding, as a broken queue is; the rest still draws.
        health.insert(0, finding("invalid", "error", None, None, epics_error))
    snapshot["health"] = health
    snapshot["git"] = facts
    return snapshot
