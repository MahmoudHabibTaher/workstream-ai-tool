"""The workstream registry, <workstreams>/workstreams.json: every workstream that exists or
ever existed. It is the one place a workstream's lifecycle status lives, and the only record
left once a folder has been pruned.

    {
      "schemaVersion": 1, "updated": "YYYY-MM-DD",
      "workstreams": [{
        "id": str, "title": str, "summary": str, "status": str,
        "taskPrefix": str | null,   # every task id starts with this, when set
        "path": str,                # the folder, relative to the repo root
        "tier": "lite" | "standard" | "full" | "decide",
        "created": "YYYY-MM-DD", "startedAt": str | null, "completedAt": str | null,
        "baseCommit": str,          # the commit the plan was written against
        "dependsOn": [str],         # other workstream ids that must be done first
        "epics": [str],             # the epics it works toward (`ws link`); absent on older rows
        "features": [str],          # the <epic>/<feature> refs it implements; each one's epic
                                    # is in `epics` too
        "progress": {"total": int, "todo": int, "in-progress": int, "blocked": int,
                     "done": int, "deferred": int},   # derived by `sync`, never by hand
        "notes": str,
        "closed": {"commit": str, "pruned": bool} | absent
      }, ...]
    }
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from workstream import decisions, epics, gitutil, plan, tasks
from workstream.errors import Refused, WsError
from workstream.fsutil import today, write_json
from workstream.project import TASKS_NAME, TEMPLATES_DIR, Project

MISSING_FILES_KEPT = 3

SCHEMA_VERSION = 1
STATUS_VALUES = ("planned", "active", "paused", "done", "abandoned")
OPEN_STATUSES = ("planned", "active", "paused")
# `done` is not here: closing goes through close(), which checks the queue first.
SETTABLE_STATUSES = ("planned", "active", "paused", "abandoned")
ID_RE = re.compile(r"^[a-z][a-z0-9_-]*$")
PREFIX_RE = re.compile(r"^[A-Z][A-Z0-9]*$")
PLACEHOLDER_RE = re.compile(r"\{\{([A-Z0-9_]+)")
# The files a workstream folder must hold, by tier. A lite workstream is a plan and a queue.
REQUIRED_FILES = {
    "lite": ("PLAN.md", TASKS_NAME),
    "standard": ("PLAN.md", TASKS_NAME, "DECISIONS.md", "PROGRESS.md", "session_handoff.md"),
    "full": ("PLAN.md", TASKS_NAME, "DECISIONS.md", "PROGRESS.md", "session_handoff.md"),
    # A decision map: its tickets are resolved by decisions, so it keeps the log.
    "decide": ("PLAN.md", TASKS_NAME, "DECISIONS.md", "PROGRESS.md", "session_handoff.md"),
}
# A file a tier starts from a different template for.
TEMPLATE_FOR = {("lite", "PLAN.md"): "PLAN.lite.md", ("decide", "PLAN.md"): "PLAN.decide.md"}


def new_registry() -> dict:
    return {"schemaVersion": SCHEMA_VERSION, "updated": today(), "workstreams": []}


def load(project: Project) -> dict:
    path = project.registry_path
    if not path.exists():
        raise WsError(f"{project.rel(path)} does not exist (run `ws init`)")
    try:
        with path.open() as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise WsError(f"{project.rel(path)}: not valid JSON: {e}") from None
    if not isinstance(data, dict) or not isinstance(data.get("workstreams"), list):
        raise WsError(f"{project.rel(path)}: not a registry (no `workstreams` list)")
    for n, row in enumerate(data["workstreams"], 1):
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"]:
            raise WsError(f"{project.rel(path)}: row {n} has no id")
    return data


def save(project: Project, data: dict) -> None:
    data["updated"] = today()
    write_json(project.registry_path, data)


def find(data: dict, ws_id: str) -> dict:
    for ws in data["workstreams"]:
        if ws["id"] == ws_id:
            return ws
    raise WsError(f"no workstream with id {ws_id!r} (see `ws list --all`)")


def count_progress(task_list: list[dict]) -> dict:
    progress = {"total": len(task_list), **{s: 0 for s in tasks.STATUS_VALUES}}
    for t in task_list:
        status = t.get("status")
        if isinstance(status, str):  # validate reports a bad one; counting shouldn't crash on it
            progress[status] = progress.get(status, 0) + 1
    return progress


def compute_progress(project: Project, ws: dict) -> dict:
    """Counted from the queue. A pruned workstream has none, so its last count stands."""
    path = project.tasks_path(ws)
    if not path.exists():
        return ws.get("progress") or count_progress([])
    try:
        return count_progress(tasks.read_raw(path)["tasks"])
    except WsError:
        return ws.get("progress") or count_progress([])


def render(text: str, values: dict) -> str:
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


REQUIRED_HINT = "[epics] required = true"


def _unique(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


def resolve_links(project: Project, epic_refs: list[str] | None,
                  feature_refs: list[str] | None) -> tuple[list[str], list[str]]:
    """(epics, features) once every ref is checked against the index; a feature brings its
    epic. A WsError names the first ref that doesn't exist."""
    epic_refs, feature_refs = epic_refs or [], feature_refs or []
    if not epic_refs and not feature_refs:
        return [], []
    index = epics.load(project)
    for ref in epic_refs:
        epics.check_ref(index, ref, feature=False)
    for ref in feature_refs:
        epics.check_ref(index, ref, feature=True)
    features = _unique(feature_refs)
    return _unique(epic_refs + [epics.epic_of(f) for f in features]), features


def create(project: Project, ws_id: str, title: str, summary: str, *,
           prefix: str | None = None, base: str | None = None,
           depends_on: list[str] | None = None, tier: str = "standard",
           under: str | None = None, epic_refs: list[str] | None = None,
           feature_refs: list[str] | None = None) -> dict:
    """Scaffold a workstream folder from the templates and register it as planned.

    `under` places it at <under>/workstreams/<id>, for work confined to one module. The epics
    and features it links to must exist, and under [epics] required it must link to one.
    """
    data = load(project)
    if not ID_RE.match(ws_id):
        raise WsError("id must be lower-case letters, digits, - or _, starting with a letter")
    if prefix is not None and not PREFIX_RE.match(prefix):
        raise WsError("prefix must be upper-case letters/digits, e.g. SP")
    if tier not in tasks.TIERS:
        raise WsError(f"tier must be one of {', '.join(tasks.TIERS)}")
    if any(w["id"] == ws_id for w in data["workstreams"]):
        raise WsError(f"workstream {ws_id!r} already registered")
    if tier == tasks.RELEASING_TIER and project.config.release_mode == "none":
        raise WsError("a full workstream ships a release, and this project has no runbook: set "
                      "[release] mode and runbook in the config, or use another tier")
    if prefix:
        clash = [w["id"] for w in data["workstreams"]
                 if w.get("taskPrefix") and (w["taskPrefix"].startswith(prefix)
                                             or prefix.startswith(w["taskPrefix"]))]
        if clash:
            raise WsError(f"prefix {prefix!r} overlaps the task prefix of {clash}")
    for dep in depends_on or []:
        find(data, dep)
    linked_epics, linked_features = resolve_links(project, epic_refs, feature_refs)
    if project.config.epics_required and not linked_epics:
        raise Refused(f"this project has {REQUIRED_HINT}: pass --epic <epic> (or "
                      "--feature <epic>/<feature>) to say what the workstream is for; "
                      "`ws epic list` shows them")

    if under:
        folder = project.inside(f"{under}/{project.config.workstreams_dir}/{ws_id}")
    else:
        folder = project.workstreams_dir / ws_id
    if folder.exists():
        raise WsError(f"{project.rel(folder)} already exists")
    folder.mkdir(parents=True)

    base = base or gitutil.rev_parse(project.root, project.config.integration, short=True)
    values = {"ID": ws_id, "TITLE": title, "DATE": today(), "BASE": base or "(unknown)",
              "INTEGRATION": project.config.integration, "SUMMARY": summary}
    for name in REQUIRED_FILES[tier]:
        if name != TASKS_NAME:
            template = TEMPLATES_DIR / TEMPLATE_FOR.get((tier, name), name)
            (folder / name).write_text(render(template.read_text(), values))
    source = f"{project.rel(folder)}/PLAN.md"
    tasks.save(folder / TASKS_NAME, tasks.new_envelope(source, tier))

    ws = {
        "id": ws_id, "title": title, "summary": summary, "status": "planned",
        "taskPrefix": prefix, "path": project.rel(folder), "tier": tier, "created": today(),
        "startedAt": None, "completedAt": None, "baseCommit": base,
        "dependsOn": depends_on or [], "epics": linked_epics, "features": linked_features,
        "progress": count_progress([]), "notes": "",
    }
    data["workstreams"].append(ws)
    save(project, data)
    return ws


def link(project: Project, ws_id: str, epic_refs: list[str] | None = None,
         feature_refs: list[str] | None = None, *, remove: bool = False) -> tuple[dict, list[str]]:
    """Add links to a workstream's row, or take them away: (the row, the refs that changed).

    A feature brings its epic, so adding one adds its epic, and removing an epic removes its
    features with it. Adding checks each ref against the index; removing only needs the row to
    hold it, so a link to an epic since deleted can still go. Under [epics] required, the last
    epic can't be removed.
    """
    epic_refs, feature_refs = epic_refs or [], feature_refs or []
    if not epic_refs and not feature_refs:
        raise WsError("name at least one --epic or --feature")
    data = load(project)
    ws = find(data, ws_id)
    have_epics, have_features = list(ws.get("epics") or []), list(ws.get("features") or [])
    if not remove:
        add_epics, add_features = resolve_links(project, epic_refs, feature_refs)
        changed = [r for r in add_epics if r not in have_epics]
        changed += [r for r in add_features if r not in have_features]
        new_epics, new_features = _unique(have_epics + add_epics), _unique(have_features
                                                                           + add_features)
    else:
        for ref in epic_refs + feature_refs:
            epics.parse_ref(ref)
        missing = [r for r in epic_refs if r not in have_epics]
        missing += [r for r in feature_refs if r not in have_features]
        if missing:
            raise WsError(f"{ws_id} isn't linked to {', '.join(missing)}")
        gone_features = [f for f in have_features
                         if f in feature_refs or epics.epic_of(f) in epic_refs]
        new_epics = [e for e in have_epics if e not in epic_refs]
        new_features = [f for f in have_features if f not in gone_features]
        changed = [e for e in have_epics if e in epic_refs] + gone_features
        refusal = unlink_refusal(project, ws, epic_refs)
        if refusal:
            raise Refused(refusal)
    ws["epics"], ws["features"] = new_epics, new_features
    if changed:
        save(project, data)
    return ws, changed


def unlink_refusal(project: Project, ws: dict, epic_refs: list[str]) -> str | None:
    """Why `link(..., remove=True)` would refuse to take these epics (and any features) off a
    row that holds them, or None if it would accept. Removing features alone never takes an
    epic, so only the epics count. The snapshot offers each unlink this accepts."""
    have_epics = list(ws.get("epics") or [])
    if (project.config.epics_required and have_epics
            and all(e in epic_refs for e in have_epics)):
        return (f"this project has {REQUIRED_HINT}, so {ws.get('id')} must keep an epic: "
                "link the new one before removing the last")
    return None


def link_problems(project: Project, ws: dict, index: dict | None = None) -> list[str]:
    """What is wrong with one row's links: an unknown or malformed ref, a feature without its
    epic, and under [epics] required, no epic at all. `index` saves reloading per row."""
    wid = ws.get("id", "?")
    problems: list[str] = []
    refs: dict[str, list[str]] = {}
    for key in ("epics", "features"):
        value = ws.get(key, [])
        if isinstance(value, list) and all(isinstance(r, str) for r in value):
            refs[key] = value
        else:
            problems.append(f"{wid}: {key} must be a list of refs, not {value!r}")
            refs[key] = []
    if project.config.epics_required and not refs["epics"]:
        problems.append(f"{wid}: links to no epic, and this project has {REQUIRED_HINT}; "
                        f"`ws link -w {wid} --epic <epic>` adds one")
    if not refs["epics"] and not refs["features"]:
        return problems
    if index is None:
        try:
            index = epics.load(project)
        except WsError as e:
            return problems + [f"{wid}: its links can't be checked: {e}"]
    for key, is_feature in (("epics", False), ("features", True)):
        for ref in refs[key]:
            try:
                epics.check_ref(index, ref, feature=is_feature)
            except WsError as e:
                problems.append(f"{wid}: {key}: {e}")
    for ref in refs["features"]:
        if "/" in ref and epics.epic_of(ref) not in refs["epics"]:
            problems.append(f"{wid}: links to feature {ref} but not to its epic "
                            f"{epics.epic_of(ref)}")
    return problems


def set_status(project: Project, ws_id: str, status: str, notes: str | None = None) -> dict:
    data = load(project)
    ws = find(data, ws_id)
    if status not in SETTABLE_STATUSES:
        raise WsError(f"status must be one of {', '.join(SETTABLE_STATUSES)}; "
                      "`ws close` closes a workstream")
    if status == "abandoned" and not notes:
        raise WsError("abandoning needs --notes saying why")
    ws["status"] = status
    if status == "active" and not ws.get("startedAt"):
        ws["startedAt"] = today()
    if status == "abandoned":
        ws["completedAt"] = ws.get("completedAt") or today()
    elif ws.get("completedAt"):
        ws["completedAt"] = None
    if notes is not None:
        ws["notes"] = notes
    ws["progress"] = compute_progress(project, ws)
    save(project, data)
    return ws


def check_claimable(project: Project, ws: dict) -> None:
    """A claim needs a workstream that is open for work, and whatever it depends on finished."""
    if ws.get("status") not in ("planned", "active"):
        raise Refused(f"{ws['id']} is {ws.get('status')}; `ws set-status active` resumes it")
    rows = load(project)["workstreams"]
    status = {w["id"]: w.get("status") for w in rows}
    waiting = [d for d in ws.get("dependsOn", []) if status.get(d) != "done"]
    if waiting:
        raise Refused(f"{ws['id']} depends on {', '.join(waiting)}, not done yet")


RELEASE_ORDER = ("none", "patch", "minor", "major")


def release_bump(task_list: list[dict]) -> tuple[str, list[str]]:
    """(the highest releaseImpact among done tasks, the done tasks that don't say). A deferred
    task shipped nothing, so it doesn't count."""
    done = [t for t in task_list if t.get("status") == "done"]
    known = [t["releaseImpact"] for t in done if t.get("releaseImpact") in RELEASE_ORDER]
    bump = max(known, key=RELEASE_ORDER.index, default="none")
    return bump, [t["id"] for t in done if t.get("releaseImpact") is None]


def sync(project: Project) -> list[str]:
    """Refresh every row's progress, moving planned to active once a task has started.
    Returns one line per thing worth saying. Never closes anything."""
    data = load(project)
    lines = []
    for ws in data["workstreams"]:
        ws["progress"] = compute_progress(project, ws)
        p = ws["progress"]
        if ws["status"] == "planned" and p["total"] - p["todo"] > 0:
            ws["status"] = "active"
            ws["startedAt"] = ws.get("startedAt") or today()
            lines.append(f"{ws['id']}: planned -> active (a task has started)")
        remaining = p["todo"] + p["in-progress"] + p["blocked"]
        if ws["status"] == "active" and p["total"] and remaining == 0:
            lines.append(f"{ws['id']}: queue is empty; `ws close -w {ws['id']}` closes it")
    save(project, data)
    lines.append(f"synced {len(data['workstreams'])} workstream(s)")
    return lines


def _commits_gone(project: Project, commits: list[str]) -> set[str]:
    """Which commit fields name hashes and none resolve. An older queue may hold a sentence around
    its hashes, or a marker with none, and neither says anything is wrong. One git call for the
    whole queue: a long one has hundreds, and a UI asks each time something changes."""
    named = {commit: re.findall(r"\b[0-9a-f]{7,40}\b", commit) for commit in commits}
    known = gitutil.existing_commits(project.root, [h for hashes in named.values() for h in hashes])
    return {commit for commit, hashes in named.items() if hashes and not known.intersection(hashes)}


def collapse_missing_files(warnings: list[str], keep: int = MISSING_FILES_KEPT) -> list[str]:
    """Files a task will create are normal, so a long list of them hides what else is there."""
    by_ws: dict[str, list[str]] = {}
    for w in warnings:
        if w.endswith(tasks.MISSING_FILES_SUFFIX):
            by_ws.setdefault(w.split(":", 1)[0], []).append(w)
    out = []
    for w in warnings:
        group = by_ws.get(w.split(":", 1)[0], []) if w.endswith(tasks.MISSING_FILES_SUFFIX) else []
        if len(group) <= keep:
            out.append(w)
        elif w is group[0]:
            first = w.split("files path ", 1)[1].removesuffix(tasks.MISSING_FILES_SUFFIX).strip()
            out.append(f"{w.split(':', 1)[0]}: {len(group)} paths in `files` don't exist yet, as with "
                       f"a file a task will create (first: {first})")
    return out


def validate_entry(project: Project, ws: dict, ids: set[str],
                   index: dict | None = None) -> tuple[list[str], list[str]]:
    """(errors, warnings) for one registry row, its links, its folder and its queue."""
    problems: list[str] = []
    warnings: list[str] = []
    wid = ws.get("id", "?")
    for field in ("id", "title", "status", "created"):
        if not ws.get(field):
            problems.append(f"{wid}: missing {field}")
    if ws.get("status") not in STATUS_VALUES:
        problems.append(f"{wid}: status {ws.get('status')!r} not in {list(STATUS_VALUES)}")
    for dep in ws.get("dependsOn", []):
        if dep not in ids:
            problems.append(f"{wid}: dependsOn unknown workstream {dep!r}")
    problems += link_problems(project, ws, index)
    pruned = (ws.get("closed") or {}).get("pruned", False)
    folder = project.folder(ws) if ws.get("id") else None
    if folder is None or not folder.is_dir():
        if not pruned:
            problems.append(f"{wid}: folder {ws.get('path') or wid} missing")
        return problems, warnings
    tier = ws.get("tier", "standard")
    required = REQUIRED_FILES.get(tier, REQUIRED_FILES["standard"])
    if not pruned:
        problems += [f"{wid}: {name} missing" for name in required
                     if not (folder / name).exists()]
    path = folder / TASKS_NAME
    if path.exists():
        queue = _queue_problems(project, ws, path, problems, warnings)
        if ws.get("status") != "planned" and queue is not None and not queue:
            problems.append(f"{wid}: status {ws.get('status')!r} but {TASKS_NAME} is empty")
    if ws.get("status") in OPEN_STATUSES:
        for name in required:
            file = folder / name
            if file.exists():
                for slot in sorted(set(PLACEHOLDER_RE.findall(file.read_text()))):
                    problems.append(f"{wid}: {name} still has the {{{{{slot}}}}} placeholder")
    return problems, warnings


def _queue_problems(project: Project, ws: dict, path: Path, problems: list[str],
                    warnings: list[str]) -> list[dict] | None:
    """Adds this queue's problems to the lists; returns its raw tasks, None if unreadable."""
    wid = ws.get("id", "?")
    try:
        queue = tasks.read_raw(path)
    except WsError as e:
        problems.append(f"{wid}: {e}")
        return None
    version = queue.get("schemaVersion")
    if version != tasks.SCHEMA_VERSION:
        problems.append(f"{wid}: {TASKS_NAME} schemaVersion {version!r} is not "
                        f"{tasks.SCHEMA_VERSION}")
    tier = ws.get("tier", "standard")
    log = path.parent / "DECISIONS.md"
    decision_ids = {e["id"] for e in decisions.parse(log.read_text())} if log.exists() else set()
    errors, task_warnings = tasks.validate_tasks(queue["tasks"], project.root, project.config, tier,
                                                 decision_ids)
    if tier == tasks.RELEASING_TIER and project.config.release_mode == "none":
        errors.append("a full workstream needs [release] mode and runbook in the config")
    problems += [f"{wid}: {e}" for e in errors]
    warnings += [f"{wid}: {w}" for w in task_warnings]
    planned_with = queue.get("protocolVersion")
    if planned_with and planned_with != tasks.PROTOCOL_VERSION:
        warnings.append(f"{wid}: planned against protocol {planned_with}; "
                        f"this is {tasks.PROTOCOL_VERSION}")
    landed = [t for t in queue["tasks"]
              if t.get("status") == "done" and isinstance(t.get("commit"), str)]
    gone = _commits_gone(project, [t["commit"] for t in landed])
    warnings += [f"{wid}: {t['id']}: commit {t['commit']} isn't in this repository; "
                 "was it rewritten?" for t in landed if t["commit"] in gone]
    prefix = ws.get("taskPrefix")
    if prefix:
        for t in queue["tasks"]:
            tid = t.get("id")
            if isinstance(tid, str) and not tid.startswith(prefix):
                problems.append(f"{wid}: task {tid} lacks prefix {prefix!r}")
    plan_path = path.parent / "PLAN.md"
    plan_text = plan_path.read_text() if plan_path.exists() else ""
    cited = plan.citation_warning(plan_text, queue["tasks"])
    if cited:
        warnings.append(f"{wid}: {cited}")
    changed = plan.approval_warning(plan_text, queue.get("plan")) if plan_path.exists() else None
    if changed:
        warnings.append(f"{wid}: {changed}")
    return queue["tasks"]


def validate_all(project: Project) -> tuple[list[str], list[str], int]:
    """(errors, warnings, row count) across the whole registry, and the epics index against
    its specs when the project has one."""
    data = load(project)
    rows = data["workstreams"]
    ids = [w.get("id") for w in rows]
    problems = [f"duplicate workstream id: {i}" for i in sorted({i for i in ids if ids.count(i) > 1})]
    prefixes = [(w.get("taskPrefix"), w.get("id")) for w in rows if w.get("taskPrefix")]
    for a, aid in prefixes:
        for b, bid in prefixes:
            if aid != bid and b.startswith(a):
                problems.append(f"task prefix {a!r} ({aid}) overlaps {b!r} ({bid})")
    warnings: list[str] = []
    try:
        index = epics.load(project)
    except WsError:
        index = None  # epics.validate reports it; each linked row says it went unchecked
    for ws in rows:
        entry_problems, entry_warnings = validate_entry(project, ws, set(ids), index)
        problems += entry_problems
        warnings += entry_warnings
    registered = {project.folder(w).resolve() for w in rows if w.get("id")}
    for path in discover_queues(project):
        if path.parent.resolve() not in registered:
            problems.append(f"unregistered workstream: {project.rel(path.parent)}")
    problems += epics.validate(project)
    return problems, warnings, len(rows)


def discover_queues(project: Project) -> list[Path]:
    """Every queue file in the repository, wherever its workstreams/ folder sits. A file of
    that name anywhere else (a test fixture, say) isn't a workstream."""
    spec = (TASKS_NAME, f"**/{TASKS_NAME}")
    found = gitutil.tracked_and_untracked(project.root, *spec)
    expected = Path(project.config.workstreams_dir).parts
    paths = {project.root / p for p in found
             if (project.root / p).is_file() and Path(p).parent.parent.parts[-len(expected):] == expected}
    # Not a git repo, or nothing tracked yet: fall back to the configured folder.
    if project.workstreams_dir.is_dir():
        paths.update(project.workstreams_dir.glob(f"*/{TASKS_NAME}"))
    return sorted(paths)


def reconcile(project: Project) -> tuple[list[str], list[str]]:
    """Registry against the tree: (added, differences).

    Adding a row for a queue the registry never knew is safe and done here, even under
    [epics] required: the row links to nothing, `ws validate` says so, and `ws link` fixes
    it, which beats leaving the queue unregistered. Everything else
    is only reported: deciding which side is right is a human call, because the usual cause
    of a disagreement is work settled without being committed.
    """
    data = load(project)
    rows = data["workstreams"]
    added = []
    known_folders = {project.folder(w).resolve() for w in rows if w.get("id")}
    known_ids = {w.get("id") for w in rows}
    differences = []
    for path in discover_queues(project):
        folder = path.parent.resolve()
        if folder in known_folders:
            continue
        ws_id = folder.name
        if ws_id in known_ids:
            differences.append(f"{project.rel(folder)}: name {ws_id!r} is already registered "
                               "at another path")
            continue
        progress = compute_progress(project, {"id": ws_id, "path": project.rel(folder)})
        rows.append({
            "id": ws_id, "title": ws_id, "summary": "", "status": "planned", "taskPrefix": None,
            "path": project.rel(folder), "tier": "standard", "created": today(),
            "startedAt": None, "completedAt": None, "baseCommit": "", "dependsOn": [],
            "epics": [], "features": [], "progress": progress, "notes": "",
        })
        known_ids.add(ws_id)
        added.append(ws_id)

    for ws in rows:
        wid = ws.get("id", "?")
        folder = project.folder(ws)
        pruned = (ws.get("closed") or {}).get("pruned", False)
        if not folder.is_dir():
            if not pruned:
                differences.append(f"{wid}: folder {ws.get('path') or wid} is gone")
            continue
        path = folder / TASKS_NAME
        if not path.exists():
            continue
        progress = compute_progress(project, ws)
        if ws.get("progress") != progress:
            differences.append(f"{wid}: recorded progress differs from the queue; "
                               "`ws sync` refreshes it")
        remaining = progress["todo"] + progress["in-progress"] + progress["blocked"]
        if ws.get("status") == "done" and remaining:
            differences.append(f"{wid}: registry says done but {remaining} task(s) are open")
        if ws.get("status") == "planned" and progress["total"] - progress["todo"] > 0:
            differences.append(f"{wid}: registry says planned but a task has started")
    if added:
        save(project, data)
    return added, differences


def _settlement(project: Project, ws: dict, done: list[str], leave_open: list[str],
                links: list[str] | None = None) -> dict | None:
    """The close record's `features`, or a WsError: every feature in `links` (by default the
    ones the row links) must be named once, with --done or --leave-open, and nothing else.
    None for a row that links no features and names none, which closes as before."""
    wid = ws.get("id", "?")
    links = list(ws.get("features") or []) if links is None else links
    named = done + leave_open
    for ref in named:
        epics.parse_ref(ref)
    both = sorted(set(done) & set(leave_open))
    if both:
        raise WsError(f"{', '.join(both)}: named with both --done and --leave-open")
    unlinked = [ref for ref in dict.fromkeys(named) if ref not in links]
    if unlinked:
        raise WsError(f"{wid} isn't linked to {', '.join(unlinked)}: --done and --leave-open "
                      f"name only its linked features ({', '.join(links) or 'none'})")
    unnamed = [ref for ref in links if ref not in named]
    if unnamed:
        raise WsError(f"{wid} links feature(s) {', '.join(unnamed)}: name each with "
                      "--done <ref> (it implemented it) or --leave-open <ref> (it didn't finish "
                      "it) to close")
    if not links:
        return None
    if done:
        index = epics.load(project)
        for ref in done:
            epics.check_ref(index, ref, feature=True)
    return {"done": list(dict.fromkeys(done)), "leftOpen": list(dict.fromkeys(leave_open))}


def _settled(ws: dict) -> list[str]:
    """The features a done row's close record already lists, done or left open."""
    record = (ws.get("closed") or {}).get("features") or {}
    return list(record.get("done") or []) + list(record.get("leftOpen") or [])


def _record_plan(project: Project, ws: dict, done: list[str], leave_open: list[str]) -> dict:
    """What `close --record` would add to a done row's close record (D026), or a WsError.

    Every linked feature the record doesn't list yet must be named once, under the same
    checks as close (D023); one it already lists can't be named again."""
    ws_id = ws["id"]
    status = ws.get("status")
    if status in OPEN_STATUSES:
        raise WsError(f"{ws_id} is {status}, not closed: --record settles features of a done "
                      "workstream; use ws close without --record")
    if status != "done":
        raise WsError(f"{ws_id} is {status}: --record settles features of a done workstream "
                      "only")
    if not ws.get("closed"):
        raise WsError(f"{ws_id} is done but has no close record (closed.commit) to add to")
    settled = _settled(ws)
    again = [ref for ref in dict.fromkeys(done + leave_open) if ref in settled]
    if again:
        raise WsError(f"{ws_id}'s close record already lists {', '.join(again)}: --record "
                      "settles only features linked after close")
    pending = [ref for ref in (ws.get("features") or []) if ref not in settled]
    if not pending and not done and not leave_open:
        raise WsError(f"{ws_id} has no linked feature its close record doesn't list: "
                      "nothing to record")
    features = _settlement(project, ws, done, leave_open, links=pending)
    return {"id": ws_id, "folder": project.folder(ws), "record": True,
            "features": features}


def close_plan(project: Project, ws_id: str, *, allow_deferred: bool = False,
               done: list[str] | None = None, leave_open: list[str] | None = None,
               record: bool = False) -> dict:
    """What closing would do, or a WsError if the queue isn't finished or a linked feature
    isn't settled. With `record`, what `close --record` would add to a done row's close
    record instead. Writes nothing."""
    ws = find(load(project), ws_id)
    if record:
        return _record_plan(project, ws, list(done or []), list(leave_open or []))
    if ws.get("status") not in OPEN_STATUSES:
        raise WsError(f"{ws_id} is {ws.get('status')}, not open")
    path = project.tasks_path(ws)
    queue = tasks.load(path, project.config)["tasks"] if path.exists() else []
    open_ids = [t["id"] for t in queue if t["status"] in tasks.OPEN_STATUSES]
    deferred = [t["id"] for t in queue if t["status"] == "deferred"]
    if open_ids:
        raise WsError(f"{ws_id} has open tasks: {', '.join(open_ids)}")
    if deferred and not allow_deferred:
        raise WsError(f"{ws_id} has deferred tasks: {', '.join(deferred)} "
                      "(--allow-deferred closes anyway)")
    features = _settlement(project, ws, list(done or []), list(leave_open or []))
    return {"id": ws_id, "folder": project.folder(ws), "tasks": len(queue), "deferred": deferred,
            "features": features}


def close(project: Project, ws_id: str, *, allow_deferred: bool = False, prune: bool = False,
          purge: bool = False, done: list[str] | None = None,
          leave_open: list[str] | None = None) -> dict:
    """Mark a finished workstream done. The row always survives.

    Every feature the row links must be settled: `done` ones get stored status done in the
    epics index, and `closed.features` records both lists, so `ws epic show` can say which
    workstream implemented what (its commit is the row's `closed.commit`).

    By default every file stays, so citations into the folder never go stale. `prune` removes
    what only a next session needed (the queue and the handoff); `purge` removes the whole
    folder. Both record the final counts and commit in the row first. Commits nothing.
    """
    plan = close_plan(project, ws_id, allow_deferred=allow_deferred, done=done,
                      leave_open=leave_open)
    if (prune or purge) and project.registry_path.resolve().is_relative_to(plan["folder"].resolve()):
        raise WsError(f"{ws_id}'s folder holds the registry itself; refusing to remove it")
    data = load(project)
    ws = find(data, ws_id)
    ws["progress"] = compute_progress(project, ws)
    ws["status"] = "done"
    ws["completedAt"] = ws.get("completedAt") or today()
    ws["closed"] = {"commit": gitutil.rev_parse(project.root, "HEAD"),
                    "pruned": prune or purge}
    if plan["features"] is not None:
        ws["closed"]["features"] = plan["features"]
        epics.mark_done(project, plan["features"]["done"])
    save(project, data)
    folder = plan["folder"]
    if purge:
        shutil.rmtree(folder, ignore_errors=True)
    elif prune:
        for name in (TASKS_NAME, "session_handoff.md"):
            (folder / name).unlink(missing_ok=True)
    return ws


def close_record(project: Project, ws_id: str, *, done: list[str] | None = None,
                 leave_open: list[str] | None = None) -> dict:
    """`ws close --record` (D026): settle the features linked to a done row after it closed.

    The done ones get stored status done, and both lists merge into the row's existing
    `closed.features`. Nothing else on the row changes: status, `closed.commit`, progress and
    the folder stay as they are. Commits nothing."""
    plan = close_plan(project, ws_id, done=done, leave_open=leave_open, record=True)
    data = load(project)
    ws = find(data, ws_id)
    closed = ws["closed"]
    record = closed.get("features") or {"done": [], "leftOpen": []}
    closed["features"] = {
        "done": list(record.get("done") or []) + plan["features"]["done"],
        "leftOpen": list(record.get("leftOpen") or []) + plan["features"]["leftOpen"]}
    epics.mark_done(project, plan["features"]["done"])
    save(project, data)
    return ws
