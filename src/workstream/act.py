"""Guarded, committed tracking writes: the only way a UI writes.

`ws act <action> -w <id> [--task <ID>] [--notes ...] --expect-registry <sha256>
[--expect-tasks <sha256>]`. One call refuses, writes and commits, so the single-writer
invariants live here, in tested Python, and not in any UI:

1. Refuse (one line on stderr, nothing written) when the checkout is not on the integration
   branch, when the registry or a tracking path of the workstream is dirty (any tracking
   path at all for `sync`), when a sha256 differs from `--expect-*` (the UI drew a stale view
   and re-snapshots), or when the transition isn't allowed: `pause` needs planned/active,
   `resume` needs paused, `unclaim` needs an in-progress task whose branch no worktree has
   checked out (the rule `snapshot` offers it by).
2. Run the write in-process, keeping the original bytes.
3. A write that changed nothing but the `updated` date puts the original bytes back and
   returns `no change`, without a commit.
4. `git commit --only -m "<id>: <action> [<task>] (ws act)" -- <changed paths>`. If the
   commit fails, the original bytes go back.

The epic writes (`epic-new`, `epic-status`, `link`, `unlink`) name a `--ref` and go through
`act_epic`, under the same rules: integration branch only; the registry and anything under the
epics folder clean; `--expect-epics` (and `--expect-registry` for link and unlink) matching;
one commit, `epic <ref>: <action>[ <status|ws>] (ws act)`.

Closing and abandoning are not actions: one is a checked decision, the other needs a reason.
There is no lock around compare-and-write; the hashes and the dirty-path guard leave a window
of milliseconds between two of one user's own sessions, which is accepted.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from workstream import decisions, epics, gitutil, registry, snapshot, tasks
from workstream.errors import Refused, WsError
from workstream.fsutil import sha256
from workstream.project import Project

ACTIONS = ("pause", "resume", "unclaim", "sync")
# The epic writes, which name a ref rather than a workstream; they go through `act_epic`.
EPIC_ACTIONS = ("epic-new", "epic-status", "link", "unlink")
# The registry status each action may start from lives in snapshot.ACTION_STATUSES, which
# also draws each registry row's `actions`.


# The fields only one kind of action takes, spelled as the key in `_field_key` makes of a CLI
# flag (`--expect-epics`) or a /api/act body field (`expectEpics`).
EPIC_FIELDS = frozenset({"ref", "title", "summary", "status", "expectepics"})
WORKSTREAM_FIELDS = frozenset({"task", "notes", "expecttasks"})


def _field_key(name: str) -> str:
    return name.lstrip("-").replace("-", "").lower()


def check_misplaced(action: str, given: dict[str, object]) -> None:
    """Refuse any name in `given` with a value that the action's kind doesn't take. Each caller
    passes its own names: the CLI its flags, /api/act its body fields; the refusal names them
    as given. Names neither kind owns (the workstream, expectRegistry) are not judged here."""
    epic = action in EPIC_ACTIONS
    foreign = WORKSTREAM_FIELDS if epic else EPIC_FIELDS
    stray = [name for name, value in given.items()
             if value is not None and _field_key(name) in foreign]
    if stray:
        kind = "workstream" if epic else "epic"
        raise Refused(f"{', '.join(stray)} applies only to {kind} actions, not {action}")


def commit_message(ws_id: str, action: str, task: str | None) -> str:
    return f"{ws_id}: {action}{f' {task}' if task else ''} (ws act)"


def check_arguments(action: str, task: str | None, notes: str | None,
                    expect_tasks: str | None) -> None:
    if action == "unclaim":
        if not task:
            raise Refused("unclaim needs --task")
        if not expect_tasks:
            raise Refused("unclaim needs --expect-tasks")
    elif task:
        raise Refused(f"--task applies only to unclaim, not {action}")
    if notes is not None and action not in ("pause", "resume"):
        raise Refused(f"--notes applies only to pause and resume, not {action}")


def dirty_refusal(dirty: list[str]) -> Refused:
    """The refusal for dirty tracking paths, naming them and the fix: a ws command that
    leaves its writes uncommitted (`ws new`, or any write without `--commit`) needs them
    committed before the next action runs."""
    return Refused(f"dirty tracking path (an orchestrator may be mid-step): "
                   f"{', '.join(dirty)}; commit {'it' if len(dirty) == 1 else 'them'} "
                   f"first (for example after `ws new`), or finish the step that wrote "
                   f"{'it' if len(dirty) == 1 else 'them'}")


def check_branch(project: Project, facts: dict) -> None:
    """Git readable, and the checkout on the integration branch."""
    if "error" in facts:
        raise Refused(f"cannot read the checkout: {facts['error']}")
    integration = project.config.integration
    if facts["branch"] != integration:
        raise Refused(f"the checkout is on {facts['branch']}, not {integration}")


def check_checkout(project: Project, facts: dict, action: str, ws_id: str,
                   rows: list[dict]) -> None:
    """The shared refusals: git readable, on the integration branch, and the paths this
    action reads and writes clean. A dirty tracking path means an orchestrator may be
    mid-step."""
    check_branch(project, facts)
    registry_rel = project.rel(project.registry_path)
    folders = snapshot.folders_by_id(project, rows)
    dirty = [p for p in facts["dirtyTracking"]
             if (owner := snapshot.tracking_owner(p, registry_rel, folders)) is not None
             and (action == "sync" or owner in ("", ws_id))]
    if dirty:
        raise dirty_refusal(dirty)


def check_revisions(registry_raw: bytes, tasks_raw: bytes | None, expect_registry: str,
                    expect_tasks: str | None) -> None:
    if sha256(registry_raw) != expect_registry:
        raise Refused("stale view: the registry changed since it was drawn; re-snapshot")
    if expect_tasks is not None and (tasks_raw is None or sha256(tasks_raw) != expect_tasks):
        raise Refused("stale view: the queue changed since it was drawn; re-snapshot")


def check_transition(action: str, ws: dict, tasks_raw: bytes | None, task: str | None,
                     facts: dict) -> None:
    allowed = snapshot.ACTION_STATUSES[action]
    if allowed is not None and ws.get("status") not in allowed:
        raise Refused(f"{action} needs status {' or '.join(allowed)}; "
                      f"{ws['id']} is {ws.get('status')}")
    if action != "unclaim":
        return
    task_list = json.loads(tasks_raw)["tasks"] if tasks_raw is not None else []
    found = next((t for t in task_list if t.get("id") == task), None)
    if found is None:
        raise Refused(f"no task {task} in {ws['id']}")
    if found.get("status") != "in-progress":
        raise Refused(f"unclaim needs an in-progress task; {task} is {found.get('status')}")
    live = {w["branch"] for w in facts.get("worktrees", []) if w.get("branch")}
    if found.get("branch") in live:
        raise Refused(f"a worktree has {found['branch']} checked out; remove it first")


def write_action(project: Project, action: str, ws_id: str, task: str | None,
                 notes: str | None, tasks_path: Path) -> None:
    if action in ("pause", "resume"):
        registry.set_status(project, ws_id, "paused" if action == "pause" else "active", notes)
        return
    if action == "unclaim":
        tasks.unclaim(tasks_path, [task], project.config)
    registry.sync(project)


def _without_updated(raw: bytes) -> object:
    data = json.loads(raw)
    if isinstance(data, dict):
        data.pop("updated", None)
    return data


def changed_paths(originals: dict[Path, bytes | None]) -> list[Path]:
    """The paths whose content changed, beyond the `updated` date every save stamps."""
    changed = []
    for path, before in originals.items():
        after = path.read_bytes() if path.exists() else None
        if after == before:
            continue
        if before is not None and after is not None and \
                _without_updated(before) == _without_updated(after):
            continue
        changed.append(path)
    return changed


def restore(originals: dict[Path, bytes | None]) -> None:
    for path, before in originals.items():
        if before is None:
            path.unlink(missing_ok=True)
        elif not path.exists() or path.read_bytes() != before:
            path.write_bytes(before)


def _git(repo_root: Path, *argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *argv], cwd=repo_root, capture_output=True, text=True)


def commit(project: Project, paths: list[Path], message: str) -> str:
    """Commit exactly these paths; returns the short hash. Raises Refused on failure."""
    rels = [project.rel(p) for p in paths]
    done = _git(project.root, "commit", "-q", "--only", "-m", message, "--", *rels)
    if done.returncode != 0:
        detail = (done.stderr or done.stdout).strip().splitlines()
        raise Refused(f"commit failed, tracking files restored: "
                      f"{detail[-1] if detail else f'exit {done.returncode}'}")
    return _git(project.root, "rev-parse", "--short", "HEAD").stdout.strip()


def act(project: Project, action: str, ws_id: str, *, task: str | None = None,
        notes: str | None = None, expect_registry: str, expect_tasks: str | None = None) -> str:
    """Refuse, write and commit one action. Returns the line to print on success; raises
    Refused (nothing written, no commit) otherwise."""
    if action not in ACTIONS:
        raise Refused(f"action must be one of {', '.join(ACTIONS)}")
    if not expect_registry:
        raise Refused(f"{action} needs --expect-registry")
    check_arguments(action, task, notes, expect_tasks)
    registry_path = project.registry_path
    try:
        rows = registry.load(project)["workstreams"]
    except WsError as e:
        raise Refused(str(e)) from None
    registry_raw = registry_path.read_bytes()
    ws = next((w for w in rows if w.get("id") == ws_id), None)
    if ws is None:
        raise Refused(f"no workstream with id {ws_id!r}")
    tasks_path = project.tasks_path(ws)
    tasks_raw = tasks_path.read_bytes() if tasks_path.exists() else None
    if tasks_raw is not None:
        try:
            tasks.load(tasks_path, project.config)
        except WsError as e:
            raise Refused(str(e)) from None

    facts = snapshot.git_facts(project, rows)
    check_checkout(project, facts, action, ws_id, rows)
    check_revisions(registry_raw, tasks_raw, expect_registry, expect_tasks)
    check_transition(action, ws, tasks_raw, task, facts)

    originals = {registry_path: registry_raw, tasks_path: tasks_raw}
    try:
        write_action(project, action, ws_id, task, notes, tasks_path)
        changed = changed_paths(originals)
        if not changed:
            restore(originals)
            return "no change"
        short = commit(project, changed, commit_message(ws_id, action, task))
    except Refused:
        restore(originals)
        raise
    except WsError as e:
        restore(originals)
        raise Refused(str(e)) from None
    except BaseException:
        restore(originals)
        raise
    return f"committed {short}: {commit_message(ws_id, action, task)}"


# --- epic writes ----------------------------------------------------------------------------


def epic_commit_message(ref: str, action: str, detail: str | None) -> str:
    """`epic <ref>: <action>[ <status|ws>] (ws act)`: a ref can also be a workstream id, so
    an epic write never commits as `<id>: <action>`."""
    return f"epic {ref}: {action}{f' {detail}' if detail else ''} (ws act)"


def check_epic_arguments(action: str, ref: str | None, ws_id: str | None, title: str | None,
                         summary: str | None, status: str | None, expect_registry: str | None,
                         expect_epics: str | None) -> None:
    if not ref:
        raise Refused(f"{action} needs --ref")
    if expect_epics is None:
        raise Refused(f"{action} needs --expect-epics (\"\" when there is no epics index)")
    if action in ("link", "unlink"):
        if not ws_id:
            raise Refused(f"{action} needs -w: it names the workstream to {action}")
        if not expect_registry:
            raise Refused(f"{action} needs --expect-registry")
    elif ws_id:
        raise Refused(f"-w applies only to link and unlink, not {action}")
    if action == "epic-new":
        if title is None or summary is None:
            raise Refused("epic-new needs --title and --summary")
    elif title is not None or summary is not None:
        raise Refused(f"--title and --summary apply only to epic-new, not {action}")
    if action == "epic-status":
        if not status:
            raise Refused("epic-status needs --status")
    elif status is not None:
        raise Refused(f"--status applies only to epic-status, not {action}")


def check_epic_checkout(project: Project, facts: dict) -> None:
    """On the integration branch, with the registry and everything under the epics folder
    clean: `tracking_owner` sees no owner for an epics path, so it is checked here."""
    check_branch(project, facts)
    registry_rel = project.rel(project.registry_path)
    epics_rel = project.rel(epics.folder(project)).rstrip("/")
    dirty = [p for p in facts["dirtyTracking"]
             if (q := p.rstrip("/")) == registry_rel or q == epics_rel
             or q.startswith(epics_rel + "/")]
    if dirty:
        raise dirty_refusal(dirty)


def check_epic_revisions(registry_raw: bytes, epics_raw: bytes | None,
                         expect_registry: str | None, expect_epics: str) -> None:
    """`--expect-epics ""` matches a missing index, as the snapshot's `revisions.epics` is."""
    if expect_registry is not None and sha256(registry_raw) != expect_registry:
        raise Refused("stale view: the registry changed since it was drawn; re-snapshot")
    if (sha256(epics_raw) if epics_raw is not None else "") != expect_epics:
        raise Refused("stale view: the epics index changed since it was drawn; re-snapshot")


def placeholder_warning(project: Project, ref: str, status: str) -> str | None:
    """The warning `ws epic status` prints when a spec moved to planned or done still has
    template placeholders."""
    epic_id, feature_id = epics.parse_ref(ref)
    path = epics.spec_path(project, epic_id, feature_id)
    slots = epics.placeholders(path.read_text()) if path.is_file() else []
    if slots and status in epics.FILLED_STATUSES:
        return (f"warning: {project.rel(path)} still has {len(slots)} template placeholder(s);"
                " `ws validate` fails until they are filled")
    return None


def _undo_epic_write(project: Project, originals: dict[Path, bytes | None],
                     added: list[Path], made_dirs: list[Path]) -> None:
    """Put the original bytes back, unstage what was added, and remove the folders the write
    created if it left them empty (innermost first)."""
    restore(originals)
    for path in added:
        _git(project.root, "reset", "-q", "--", project.rel(path))
    for folder in made_dirs:
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def act_epic(project: Project, action: str, *, ref: str | None, ws_id: str | None = None,
             title: str | None = None, summary: str | None = None, status: str | None = None,
             expect_registry: str | None = None, expect_epics: str | None = None) -> str:
    """Refuse, write and commit one epic action, as `act` does for a workstream's. Returns the
    line(s) to print on success; raises Refused (nothing written, no commit) otherwise.

    `epic-new` runs `epics.create`, `epic-status` `epics.set_status`, and `link`/`unlink`
    `registry.link`, with the ref as an epic or a feature by its shape. A new file (the spec,
    or the index in a project that had none) is staged before the commit, since
    `git commit --only` refuses a path git has never seen."""
    if action not in EPIC_ACTIONS:
        raise Refused(f"action must be one of {', '.join(EPIC_ACTIONS)}")
    check_epic_arguments(action, ref, ws_id, title, summary, status, expect_registry,
                         expect_epics)
    registry_path, index_path = project.registry_path, epics.index_path(project)
    try:
        rows = registry.load(project)["workstreams"]
        epics.load(project)
        epic_id, feature_id = epics.parse_ref(ref)
    except WsError as e:
        raise Refused(str(e)) from None
    registry_raw = registry_path.read_bytes()
    epics_raw = index_path.read_bytes() if index_path.exists() else None

    check_epic_checkout(project, snapshot.git_facts(project, rows))
    check_epic_revisions(registry_raw, epics_raw, expect_registry, expect_epics)

    originals: dict[Path, bytes | None] = {index_path: epics_raw}
    made_dirs: list[Path] = []
    if action == "epic-new":
        spec = epics.spec_path(project, epic_id, feature_id)
        originals[spec] = spec.read_bytes() if spec.is_file() else None
        made_dirs = [d for d in (spec.parent, epics.folder(project)) if not d.exists()]
    if action in ("link", "unlink"):
        originals[registry_path] = registry_raw
    detail = status if action == "epic-status" else ws_id
    message = epic_commit_message(ref, action, detail)
    added: list[Path] = []
    try:
        if action == "epic-new":
            epics.create(project, ref, title, summary)
        elif action == "epic-status":
            epics.set_status(project, ref, status)
        else:
            refs = ([], [ref]) if feature_id else ([ref], [])
            registry.link(project, ws_id, *refs, remove=action == "unlink")
        changed = changed_paths(originals)
        if not changed:
            _undo_epic_write(project, originals, added, made_dirs)
            line = "no change"
        else:
            for path in changed:
                if originals[path] is None:
                    _git(project.root, "add", "--", project.rel(path))
                    added.append(path)
            line = f"committed {commit(project, changed, message)}: {message}"
    except Refused:
        _undo_epic_write(project, originals, added, made_dirs)
        raise
    except WsError as e:
        _undo_epic_write(project, originals, added, made_dirs)
        raise Refused(str(e)) from None
    except BaseException:
        _undo_epic_write(project, originals, added, made_dirs)
        raise
    warning = placeholder_warning(project, ref, status) if action == "epic-status" else None
    return f"{line}\n{warning}" if warning else line


def commit_claim(project: Project, ws: dict, ids: list[str], base: str | None,
                 by: str | None) -> tuple[str, str]:
    """Claim a batch and commit it on the integration branch, in one step. (base, commit).

    Workers branch from this commit, since their queue and registry come from it. Nothing else
    can be mid-write here: uncommitted tracking files are refused, and a claim that can't be
    committed is undone.
    """
    rows = registry.load(project)["workstreams"]
    check_checkout(project, snapshot.git_facts(project, rows), "claim", ws["id"], rows)
    base = base or gitutil.rev_parse(project.root, "HEAD")
    queue = project.tasks_path(ws)
    problems = tasks.batch_problems(tasks.load(queue, project.config)["tasks"], ids)
    if problems:
        raise Refused("claimed nothing:\n" + "\n".join(f"  - {p}" for p in problems))
    originals = {path: path.read_bytes() for path in (queue, project.registry_path)}
    try:
        tasks.claim(queue, ids, base, by, project.config)
        registry.sync(project)
        short = commit(project, changed_paths(originals),
                       f"{ws['id']}: claim {', '.join(ids)}")
    except BaseException:
        restore(originals)
        raise
    return base, short


def release_waiting(project: Project, log: Path, queue: Path) -> list[str]:
    """After a closing entry: clear needsUserDecision on the queue's open tasks whose awaits
    the log no longer holds open, saving the queue only if one was released. Returns their ids."""
    if not queue.exists():
        return []
    data = tasks.load(queue, project.config)
    still_open = [e["id"] for e in decisions.open_entries(decisions.parse(log.read_text()))]
    released = tasks.release_awaiting(data, still_open)
    if released:
        tasks.save(queue, data)
    return released


def commit_decision(project: Project, ws: dict, date: str, who: str, title: str,
                    why: str, queue: Path | None = None) -> tuple[str, str, list[str]]:
    """Record a decision and commit it in one step: DECISIONS.md, and with `queue` (a closing
    decision) the queue too, with the tasks it releases. (decision id, commit, released ids).
    A failure restores both files.

    A lite workstream has no log until its first decision, and `git commit --only` refuses an
    untracked path, so a new file is staged first and unstaged again if the commit fails.
    """
    rows = registry.load(project)["workstreams"]
    check_checkout(project, snapshot.git_facts(project, rows), "decide", ws["id"], rows)
    path = project.folder(ws) / "DECISIONS.md"
    originals = {path: path.read_bytes() if path.exists() else None}
    if queue is not None and queue.exists():
        originals[queue] = queue.read_bytes()
    new_log = originals[path] is None
    try:
        number = decisions.record(path, date, who, title, why)
        released = release_waiting(project, path, queue) if queue in originals else []
        if new_log:
            _git(project.root, "add", "--", project.rel(path))
        paths = [path] + ([queue] if released else [])
        short = commit(project, paths, f"{ws['id']}: {number}")
    except BaseException:
        restore(originals)
        if new_log:
            _git(project.root, "reset", "-q", "--", project.rel(path))
        raise
    return number, short, released
