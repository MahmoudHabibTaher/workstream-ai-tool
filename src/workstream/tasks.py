"""The task queue: tasks_list.json's schema, its one validator, and every write to it.

Envelope, schema version 3:

    {
      "schemaVersion": 3, "source": str, "updated": "YYYY-MM-DD",
      "protocolVersion": str,      # the protocol this workstream was planned against
      "tier": "lite" | "standard" | "full" | "decide",
      "scope": {"inScope": [str], "outOfScope": [str], "rule": str},   # optional
      "plan": {"approvedBy": str, "approvedAt": "YYYY-MM-DD", "sha256": str},   # from a plan
      "tasks": [...]
    }

A task is the fields in FIELD_TYPES; a field this schema doesn't know is kept, at the end.
`verify` holds keys into the config's [commands], or a raw command (anything with a space).
Writes here take a Config, because what `requires` allows and which kinds need which
verification is the project's call.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from workstream import graph
from workstream.config import Config
from workstream.errors import WsError
from workstream.fsutil import now_iso, today, write_json

SCHEMA_VERSION = 3
PROTOCOL_VERSION = "1"
TIERS = ("lite", "standard", "full", "decide")
# The tier that ships: only this one must say what each task does to a release.
RELEASING_TIER = "full"
# Tiers on which a plan must state requirements and cite every one, and a task of a kind in
# [cases] kinds must state a case.
REQUIREMENT_TIERS = ("standard", "full")
# Tiers on which `ws add` to a seeded queue must name a logged decision (`--because`).
LOGGED_TIERS = ("standard", "full", "decide")
# A decision map: its tasks are tickets, resolved by a recorded decision, not verify commands.
DECIDE_TIER = "decide"
# The kinds a ticket on a decide map may be.
TICKET_KINDS = ("research", "prototype", "grilling", "task")
# The ticket kinds that need the user, so must list `user` in requires.
HITL_KINDS = ("grilling", "prototype")
HITL_REQUIRES = "user"
STATUS_VALUES = ("todo", "in-progress", "blocked", "done", "deferred")
# The statuses the open-task rules apply to; done and deferred are history.
OPEN_STATUSES = ("todo", "in-progress", "blocked")
# The statuses `unclaim` takes a task back to todo from: started, not finished.
UNCLAIMABLE_STATUSES = ("in-progress", "blocked")
MODE_VALUES = ("background", "foreground")
RELEASE_IMPACT_VALUES = ("none", "patch", "minor", "major")
ACCEPTANCE_KINDS = ("command", "manual")
# Written by the CLI as a task runs; `reset` clears them.
RUNTIME_FIELDS = ("startedAt", "baseCommit", "claimedBy", "completedAt", "commit", "verification",
                  "blockedReason")

# Every field but id/phase/priority/title, in the order a task is written.
TASK_FIELD_DEFAULTS = {
    "kind": "",
    "findings": [],
    "summary": "",
    "files": [],
    "docs": [],
    "acceptance": [],
    "verify": [],
    "branch": "",
    "blockedBy": [],
    "needsUserDecision": False,
    "awaits": [],  # the open decisions this task waits on; seed derives needsUserDecision
    "addedBy": None,  # the decision that added it to an approved queue (`ws add --because`)
    "notes": "",
    "mode": "background",
    "requires": [],
    "releaseImpact": None,
    "status": "todo",
    "startedAt": None,
    "baseCommit": None,
    "claimedBy": None,
    "completedAt": None,
    "commit": None,
    "verification": None,
    "blockedReason": None,
}
FIELD_ORDER = ["id", "phase", "priority", "title", *TASK_FIELD_DEFAULTS]
# Without one of these a task can't be queued; every other field reads as its default.
REQUIRED_FIELDS = ("id", "phase", "priority", "title", "status")

STR, OPT_STR, OPT_OBJECT, INT, BOOL, STR_LIST, ACCEPTANCE = (
    "str", "str|null", "object|null", "int", "bool", "str_list", "acceptance")
FIELD_TYPES = {
    "id": STR, "phase": INT, "priority": INT, "title": STR, "kind": STR,
    "findings": STR_LIST, "summary": STR, "files": STR_LIST, "docs": STR_LIST,
    "acceptance": ACCEPTANCE, "verify": STR_LIST, "branch": OPT_STR, "blockedBy": STR_LIST,
    "needsUserDecision": BOOL, "awaits": STR_LIST, "addedBy": OPT_STR, "notes": STR, "mode": STR,
    "requires": STR_LIST,
    "releaseImpact": OPT_STR, "status": STR, "startedAt": OPT_STR, "baseCommit": OPT_STR,
    "claimedBy": OPT_STR, "completedAt": OPT_STR, "commit": OPT_STR, "verification": OPT_OBJECT,
    "blockedReason": OPT_STR,
}
TYPE_DESCRIPTIONS = {
    STR: "a string", OPT_STR: "a string or null", OPT_OBJECT: "an object or null", INT: "an integer", BOOL: "a boolean",
    STR_LIST: "a list of strings",
    ACCEPTANCE: "a list of strings or {text, kind} objects",
}
# An id names a file, a worktree folder and a branch, and git may read it as an option.
MARKS_RE = re.compile(r"\(changed by (D\d+(?:, D\d+)*)\)")
MARKS_AT_END_RE = re.compile(r"\s*\(changed by (D\d+(?:, D\d+)*)\)\s*\Z")
TASK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
CASE_ID_RE = re.compile(r"^C[0-9]+$")
# Ends the warning for an open task's `files` path that doesn't exist: expected on any task
# that creates the file, so the health findings leave it out.
MISSING_FILES_SUFFIX = "does not exist (yet)"
MISSING_CASES_SUFFIX = "must state a case on an acceptance item ([cases] kinds)"
BARE_DECISION = "needsUserDecision with nothing in awaits; name the open decision it waits on"
# What a shell doesn't read as an operator: a quoted string or an escaped character.
SHELL_QUOTED_RE = re.compile(r"""\\.|'[^']*'|"(?:\\.|[^"\\])*\"""", re.DOTALL)
# Leading assignments on a command. An assignment followed by no command (`A=1 && b`) sets
# a shell variable that does last, so a word has to come next.
ENV_PREFIX_RE = re.compile(r"\s*((?:[A-Za-z_]\w*=[^\s;&|]*\s+)+)(?![A-Za-z_]\w*=)[^\s;&|]")
COMMAND_SEPARATOR_RE = re.compile(r"&&|\||;")


# --- reading and writing the file ---------------------------------------------------------


def read_raw(path: Path) -> dict:
    if not path.exists():
        raise WsError(f"{path} does not exist")
    try:
        with path.open() as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise WsError(f"{path}: not valid JSON: {e}") from None
    if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
        raise WsError(f"{path}: not a task queue (no `tasks` list)")
    if not all(isinstance(t, dict) for t in data["tasks"]):
        raise WsError(f"{path}: every task must be an object")
    return data


def load(path: Path, config: Config) -> dict:
    """Read a queue with every task normalized: runtime fields defaulted, keys in order."""
    data = read_raw(path)
    version = data.get("schemaVersion")
    if version != SCHEMA_VERSION:
        raise WsError(f"{path}: schemaVersion {version!r} is not {SCHEMA_VERSION}")
    if not all(is_queueable(t) for t in data["tasks"]):
        raise WsError(f"{path}: a task is malformed; `ws validate` says which")
    data["tasks"] = [normalize_task(t, config) for t in data["tasks"]]
    return data


def save(path: Path, data: dict) -> None:
    """Write the queue sorted by priority, stamped with the current schemaVersion first."""
    data["tasks"].sort(key=lambda t: t["priority"])
    rest = {k: v for k, v in data.items() if k != "schemaVersion"}
    write_json(path, {"schemaVersion": SCHEMA_VERSION, **rest})


def new_envelope(source: str, tier: str = "standard") -> dict:
    return {"schemaVersion": SCHEMA_VERSION, "source": source, "updated": today(),
            "protocolVersion": PROTOCOL_VERSION, "tier": tier, "tasks": []}


def default_mode(task: dict, config: Config) -> str:
    """`mode` when a task doesn't give one: foreground if `requires` forces it."""
    requires = task.get("requires") or []
    forced = isinstance(requires, list) and any(r in config.foreground_requires for r in requires)
    return "foreground" if forced else "background"


def normalize_task(task: dict, config: Config) -> dict:
    """The task with every absent field defaulted and keys in FIELD_ORDER, any field the
    schema doesn't know at the end, so each CLI write gives every task one shape."""
    task = dict(task)
    if "mode" not in task:
        task["mode"] = default_mode(task, config)
    for field, default in TASK_FIELD_DEFAULTS.items():
        task.setdefault(field, list(default) if isinstance(default, list) else default)
    ordered = {k: task[k] for k in FIELD_ORDER if k in task}
    ordered.update({k: v for k, v in task.items() if k not in ordered})
    return ordered


def release_awaiting(queue: dict, still_open_ids) -> list[str]:
    """Clear needsUserDecision on every open task whose awaits are all closed now. Returns the
    released ids, in queue order. A task with nothing in awaits is left alone: nothing says what
    it waits on, so no closing can release it."""
    still_open = set(still_open_ids)
    released = []
    for t in queue["tasks"]:
        awaits = t.get("awaits") or []
        if (t.get("status") in OPEN_STATUSES and t.get("needsUserDecision") and awaits
                and not any(d in still_open for d in awaits)):
            t["needsUserDecision"] = False
            released.append(t["id"])
    return released


def find_task(data: dict, task_id: str) -> dict:
    for t in data["tasks"]:
        if t["id"] == task_id:
            return t
    raise WsError(f"no task with id {task_id!r}")


def find_task_by_prefix(data: dict, text: str) -> dict:
    """The task with this id, or the one task whose id starts with it: for commands that
    only read, where a typo can't change anything."""
    exact = [t for t in data["tasks"] if t["id"] == text]
    if exact:
        return exact[0]
    matches = [t for t in data["tasks"] if t["id"].startswith(text)]
    if len(matches) == 1:
        return matches[0]
    if matches:
        raise WsError(f"{text!r} matches {', '.join(t['id'] for t in matches)}")
    raise WsError(f"no task with id {text!r}")


def is_queueable(task: dict) -> bool:
    """Whether a task is sound enough for the graph functions. `validate` names what's wrong
    with one that isn't; everything else refuses it rather than crash or misread it."""
    return (isinstance(task.get("id"), str) and TASK_ID_RE.match(task["id"]) is not None
            and is_type(task.get("phase"), INT)
            and is_type(task.get("priority"), INT)
            and isinstance(task.get("status"), str)
            and is_type(task.get("blockedBy", []), STR_LIST))


def verify_commands(task: dict, config: Config) -> list[tuple[str, str]]:
    """(label, command) for each entry of a task's verify. A raw command labels itself; a
    key with no command in the config reads as an empty command, for the caller to flag."""
    resolved = []
    for entry in task.get("verify", []):
        if is_raw_command(entry):
            resolved.append((entry, entry))
        else:
            resolved.append((entry, config.commands.get(entry, "")))
    return resolved


def is_raw_command(entry: str) -> bool:
    return any(c.isspace() for c in entry)


def acceptance_text(item: object) -> str:
    if isinstance(item, dict):
        suffix = " (manual)" if item.get("kind") == "manual" else ""
        if item.get("expect"):
            suffix += f" (the output must contain `{item['expect']}`)"
        ids = [case_id for case_id, _ in item_cases(item)]
        if ids:
            suffix += f" (cases {', '.join(ids)})"
        return f"{item.get('text', '')}{suffix}"
    return str(item)


def acceptance_lines(task: dict) -> list[str]:
    """The numbered acceptance items, each with its cases on the lines under it."""
    lines = []
    held = held_cases(task)
    for n, item in enumerate(task.get("acceptance", []), 1):
        lines.append(f"{n}. {acceptance_text(item)}")
        lines += [f"   - {case_id}{' (holds)' if case_id in held else ''}: {text}"
                  for case_id, text in item_cases(item)]
    return lines


def held_cases(task: dict) -> set[str]:
    """The ids of the task's cases marked `holds`: behaviour that must stay unchanged, so the
    case's test passes on the base as well as on the branch."""
    items = task.get("acceptance", [])
    return {c["id"] for item in (items if isinstance(items, list) else [])
            if isinstance(item, dict) and isinstance(item.get("cases"), list)
            for c in item["cases"]
            if isinstance(c, dict) and isinstance(c.get("id"), str) and c.get("holds") is True}


def item_cases(item: object) -> list[tuple[str, str]]:
    """(id, text) for each case of one acceptance item. A malformed case is left out: this is
    read before anything is validated, and `ws validate` names it."""
    found = item.get("cases") if isinstance(item, dict) else None
    return [(c["id"], c["case"]) for c in (found if isinstance(found, list) else [])
            if isinstance(c, dict) and isinstance(c.get("id"), str)
            and isinstance(c.get("case"), str)]


def cases(task: dict) -> list[tuple[int, str, str]]:
    """(item number, id, text) for each case of the task, in order."""
    return [(n, case_id, text) for n, item in enumerate(task.get("acceptance", []), 1)
            for case_id, text in item_cases(item)]


def missing_cases(task: dict, config: Config) -> bool:
    """Whether the task's kind must state cases and it has none."""
    return (task.get("kind") in config.case_kinds
            and not (is_type(task.get("acceptance", []), ACCEPTANCE) and cases(task)))


def missing_cases_message(task: dict, label: str) -> str:
    return f"{label}: kind {task['kind']!r} {MISSING_CASES_SUFFIX}"


def expected_outputs(task: dict) -> list[tuple[int, str]]:
    """(item number, literal) for each acceptance item naming the output it expects."""
    return [(n, item["expect"]) for n, item in enumerate(task.get("acceptance", []), 1)
            if isinstance(item, dict) and isinstance(item.get("expect"), str) and item["expect"]]


# --- validation ---------------------------------------------------------------------------


def is_type(value: object, kind: str) -> bool:
    if kind == STR:
        return isinstance(value, str)
    if kind == OPT_STR:
        return value is None or isinstance(value, str)
    if kind == OPT_OBJECT:
        return value is None or isinstance(value, dict)
    if kind == INT:
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == BOOL:
        return isinstance(value, bool)
    if kind == ACCEPTANCE:
        return isinstance(value, list) and all(_is_acceptance_item(v) for v in value)
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def _is_acceptance_item(item: object) -> bool:
    if isinstance(item, str):
        return True
    return (isinstance(item, dict) and isinstance(item.get("text"), str)
            and item.get("kind", "command") in ACCEPTANCE_KINDS)


def _label(task: dict, n: int) -> str:
    return task["id"] if isinstance(task.get("id"), str) and task["id"] else f"task #{n + 1}"


def _expect_errors(task: dict, label: str) -> list[str]:
    """An `expect` must be something `ws verify` can look for, in a log a command wrote."""
    items = task.get("acceptance", [])
    errors = []
    for n, item in enumerate(items if isinstance(items, list) else [], 1):
        if not isinstance(item, dict) or "expect" not in item:
            continue
        where = f"{label}: acceptance {n}"
        if item.get("kind") == "manual":
            errors.append(f"{where}: a manual item has no command output to expect")
        elif not isinstance(item["expect"], str) or not item["expect"].strip():
            errors.append(f"{where}: expect must be a non-empty string")
        elif not task.get("verify"):
            errors.append(f"{where}: expect needs a verify command to read the output of")
    return errors


def _case_errors(task: dict, label: str) -> list[str]:
    """Cases must be ones a test can be linked to: named once each, on a checkable item."""
    items = task.get("acceptance", [])
    errors = []
    seen: set[str] = set()
    for n, item in enumerate(items if isinstance(items, list) else [], 1):
        if not isinstance(item, dict) or "cases" not in item:
            continue
        where = f"{label}: acceptance {n}"
        if item.get("kind") == "manual":
            errors.append(f"{where}: a manual item has no test to link a case to")
        if not task.get("verify"):
            errors.append(f"{where}: cases need a verify command, or nothing checks them")
        if not isinstance(item["cases"], list) or not item["cases"]:
            errors.append(f"{where}: cases must be a non-empty list of {{id, case}} objects")
            continue
        for case in item["cases"]:
            if not isinstance(case, dict):
                errors.append(f"{where}: a case must be an {{id, case}} object, got {case!r}")
                continue
            case_id, text = case.get("id"), case.get("case")
            if not isinstance(case_id, str) or not CASE_ID_RE.fullmatch(case_id):
                errors.append(f"{where}: case id {case_id!r} must be C and a number, as C1")
            elif case_id in seen:
                errors.append(f"{where}: duplicate case id {case_id}")
            else:
                seen.add(case_id)
            if not isinstance(text, str) or not text.strip():
                errors.append(f"{where}: case {case_id} must say its situation and outcome")
            if "holds" in case and not isinstance(case["holds"], bool):
                errors.append(f"{where}: case {case_id} holds must be true or false, "
                              f"got {case['holds']!r}")
    return errors


def _typed_field_errors(task: dict, label: str, config: Config) -> list[str]:
    """Bad enum values in mode/requires/releaseImpact; absent fields read as defaults."""
    errors = []
    mode = task.get("mode", "background")
    if isinstance(mode, str) and mode not in MODE_VALUES:
        errors.append(f"{label}: mode {mode!r} not in {list(MODE_VALUES)}")
    requires = task.get("requires", [])
    if is_type(requires, STR_LIST):
        for r in requires:
            if r not in config.requires_values:
                errors.append(f"{label}: requires {r!r} not in {list(config.requires_values)}")
    impact = task.get("releaseImpact")
    if isinstance(impact, str) and impact not in RELEASE_IMPACT_VALUES:
        errors.append(f"{label}: releaseImpact {impact!r} not in {list(RELEASE_IMPACT_VALUES)}")
    return errors


def _mode_conflict(task: dict, config: Config) -> list[str]:
    """The `requires` entries that force foreground on a task whose mode isn't foreground."""
    requires = task.get("requires", [])
    if not is_type(requires, STR_LIST) or task.get("mode", "background") == "foreground":
        return []
    return [r for r in requires if r in config.foreground_requires]


def _field_errors(task: dict, label: str, config: Config) -> list[str]:
    errors = [f"{label}: missing {f}" for f in REQUIRED_FIELDS if f not in task]
    for field, kind in FIELD_TYPES.items():
        if field in task and not is_type(task[field], kind):
            errors.append(
                f"{label}: {field} must be {TYPE_DESCRIPTIONS[kind]}, got {task[field]!r}")
    errors += _expect_errors(task, label)
    errors += _case_errors(task, label)
    for field in ("id", "title"):
        if task.get(field) == "":
            errors.append(f"{label}: {field} is empty")
    if isinstance(task.get("id"), str) and task["id"] and not TASK_ID_RE.match(task["id"]):
        errors.append(f"{label}: id must be letters, digits, '.', '_' or '-', starting with a "
                      "letter or digit")
    status = task.get("status")
    if isinstance(status, str) and status not in STATUS_VALUES:
        errors.append(f"{label}: status {status!r} not in {list(STATUS_VALUES)}")
    return errors + _typed_field_errors(task, label, config)


def _duplicates(tasks: list[dict]) -> list[str]:
    problems = []
    ids = [t["id"] for t in tasks if isinstance(t.get("id"), str)]
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        problems.append(f"duplicate id: {dup}")
    priorities = [t["priority"] for t in tasks if is_type(t.get("priority"), INT)]
    for dup in sorted({p for p in priorities if priorities.count(p) > 1}):
        problems.append(f"duplicate priority: {dup}")
    return problems


def _verify_errors(task: dict, label: str, config: Config) -> list[str]:
    """Unknown verify keys, and the keys this task's kind must verify with but doesn't."""
    verify = task.get("verify", [])
    if not is_type(verify, STR_LIST):
        return []
    errors = [f"{label}: verify key {v!r} is not in [commands]" for v in verify
              if not is_raw_command(v) and v not in config.commands]
    kind = task.get("kind")
    if isinstance(kind, str):
        # A key the project has no command for can't be demanded: a project may have no
        # compile step at all.
        needed = [k for k in config.adequacy.get(kind, []) if k in config.commands]
        missing = [k for k in needed if k not in verify]
        if missing:
            errors.append(f"{label}: kind {kind!r} must verify with {', '.join(missing)}")
    return errors


def _ticket_errors(task: dict, label: str, config: Config) -> list[str]:
    """A decide-map ticket's kind outside TICKET_KINDS, or a HITL kind without `user` in
    requires (saying why when the project's [requires] doesn't allow `user`)."""
    kind = task.get("kind")
    if kind not in TICKET_KINDS:
        return [f"{label}: kind {kind!r} is not a ticket type on a decide map; it must be one "
                f"of {', '.join(TICKET_KINDS)}"]
    requires = task.get("requires", [])
    if kind in HITL_KINDS and not (is_type(requires, STR_LIST) and HITL_REQUIRES in requires):
        message = (f"{label}: a {kind} ticket needs the user: it must list requires "
                   f"[{HITL_REQUIRES!r}]")
        if HITL_REQUIRES not in config.requires_values:
            message += (f", but [requires] doesn't allow {HITL_REQUIRES!r}, so add it to "
                        f"[requires] values to write one")
        elif HITL_REQUIRES not in config.foreground_requires:
            message += (f", and [requires] foreground must include {HITL_REQUIRES!r} so it "
                        f"runs in the foreground")
        return [message]
    return []


def _gate_errors(task: dict, label: str, config: Config,
                 tier: str = "standard") -> list[str]:
    """What a blocking [gates] setting would stop at settle, reported early: an open task with
    no `files` under scope = "block", or no verify commands under verify = "block". A ticket
    on a decide map is resolved by a decision, so neither gate applies to it."""
    if tier == DECIDE_TIER:
        return []
    errors = []
    if config.scope_gate == "block" and not task.get("files"):
        errors.append(f'{label}: lists no files, which [gates] scope = "block" needs')
    verify = task.get("verify", [])
    if config.verify_gate == "block" and is_type(verify, STR_LIST) and not verify:
        errors.append(f'{label}: has no verify commands, which [gates] verify = "block" needs')
    return errors


def _short_env_prefix(command: str) -> list[str]:
    """The variables a command sets for its first step only: `A=1 a && b` leaves b without A."""
    unquoted = SHELL_QUOTED_RE.sub("Q", command)
    prefix = ENV_PREFIX_RE.match(unquoted)
    if not prefix or not COMMAND_SEPARATOR_RE.search(unquoted, prefix.end()):
        return []
    return [word.split("=", 1)[0] for word in prefix.group(1).split()]


def _verify_warnings(task: dict, label: str, config: Config) -> list[str]:
    """A warning for each verify command whose leading assignment stops at its first step."""
    if not is_type(task.get("verify", []), STR_LIST):
        return []
    warnings = []
    for entry, command in verify_commands(task, config):
        names = _short_env_prefix(command)
        if names:
            warnings.append(f"{label}: verify {entry!r} sets {', '.join(names)} for its first "
                            f"command only; the rest runs without it (export it, or use "
                            f"separate verify entries that each set it: each entry runs in "
                            f"its own shell)")
    return warnings


def _names_file(text: str, name: str) -> bool:
    """Whether the text names this file whole, so `MY_DECISIONS.md` isn't `DECISIONS.md`."""
    return re.search(rf"(?<![\w.-]){re.escape(name)}(?![\w-])(?!\.\w)", text) is not None


def tracking_file_warnings(task: dict, n: int = 0) -> list[str]:
    """A warning for each acceptance item of an open task that names a tracking file. Never an
    error: a test about one of these files is a legitimate item."""
    # Imported here: the hook imports modules that import this one.
    from workstream.hook import WRITERS, WRITTEN_BY
    acceptance = task.get("acceptance")
    if task.get("status") not in OPEN_STATUSES or not isinstance(acceptance, list):
        return []
    warnings = []
    for number, item in enumerate(acceptance, 1):
        named = [name for name in WRITERS if _names_file(acceptance_text(item), name)]
        if named:
            # A file with no WRITTEN_BY entry yet still warns, with a generic writer.
            parts = [f"{name}, written by {WRITTEN_BY.get(name, '`ws`')}" for name in named]
            each = ", and ".join([", ".join(parts[:-1]), parts[-1]] if len(parts) > 1 else parts)
            warnings.append(f"{_label(task, n)}: acceptance {number} names {each}, not the "
                            f"worker, so the item should ask for the evidence or a proposed "
                            f"decision")
    return warnings


def validate_tasks(tasks: list[dict], repo_root: Path, config: Config,
                   tier: str = "standard",
                   decision_ids: set[str] | None = None) -> tuple[list[str], list[str]]:
    """Every integrity problem in a queue, as (errors, warnings).

    Errors: a missing or ill-typed field, a bad enum value, duplicate ids or priorities, an
    unknown, self or cyclic blockedBy, a done task without a commit, addedBy naming a decision
    not in `decision_ids`, and, on open tasks
    only, a missing releaseImpact (on a full workstream), a docs path that doesn't
    exist, a mode that requires contradicts, an unknown verify key, a verify that falls
    short of the task's kind, no files or no verify commands where [gates] makes that gate
    block (not on a decide map), on a decide map a kind outside TICKET_KINDS or a HITL kind
    without requires user, cases with no [cases] command, or awaits naming a decision not in `decision_ids` (the log's
    ids; None skips the check). Warnings: an open task's needsUserDecision with nothing in
    awaits, a files path missing on an open task (it may be one the task creates), an open task's verify command whose leading VAR=x stops at its first
    step, an open task's acceptance item naming a tracking file, an open task
    that missing_cases names on a tier in REQUIREMENT_TIERS, and two open tasks in the
    same phase, neither waiting on the other, that name the same files path. Open-only rules keep a finished queue valid untouched.
    """
    errors: list[str] = []
    warnings: list[str] = []
    blocked_by = graph.blocked_by_graph(tasks)

    for n, t in enumerate(tasks):
        label = _label(t, n)
        errors += _field_errors(t, label, config)
        for b in blocked_by.get(t["id"], []) if isinstance(t.get("id"), str) else []:
            if b == t["id"]:
                errors.append(f"{label}: blockedBy references itself")
            elif b not in blocked_by:
                errors.append(f"{label}: blockedBy references unknown id {b!r}")
        if t.get("status") == "done" and not t.get("commit"):
            errors.append(f"{label}: done without a commit")
        added_by = t.get("addedBy")
        if decision_ids is not None and isinstance(added_by, str) and added_by not in decision_ids:
            errors.append(f"{label}: addedBy {added_by}, which DECISIONS.md doesn't have")
        if t.get("status") not in OPEN_STATUSES:
            continue
        if tier == RELEASING_TIER and t.get("releaseImpact") is None:
            errors.append(f"{label}: open task has no releaseImpact")
        for path in t.get("docs", []) if is_type(t.get("docs", []), STR_LIST) else []:
            if not (repo_root / path).exists():
                errors.append(f"{label}: docs path {path!r} does not exist")
        forcing = _mode_conflict(t, config)
        if forcing:
            errors.append(f"{label}: requires {forcing} but mode is "
                          f"{t.get('mode', 'background')!r}; it must be 'foreground'")
        errors += _verify_errors(t, label, config)
        errors += _gate_errors(t, label, config, tier)
        if tier == DECIDE_TIER:
            errors += _ticket_errors(t, label, config)
        if is_type(t.get("acceptance", []), ACCEPTANCE) and cases(t) and not config.case_command:
            errors.append(f"{label}: has cases but the project has no [cases] command")
        if tier in REQUIREMENT_TIERS and missing_cases(t, config):
            warnings.append(missing_cases_message(t, label))
        warnings += _verify_warnings(t, label, config)
        awaits = t.get("awaits", [])
        if is_type(awaits, STR_LIST):
            if t.get("needsUserDecision") is True and not awaits:
                warnings.append(f"{label}: {BARE_DECISION}")
            if decision_ids is not None:
                errors += [f"{label}: awaits {d}, which DECISIONS.md doesn't have"
                           for d in awaits if d not in decision_ids]
        warnings += tracking_file_warnings(t, n)
        for path in t.get("files", []) if is_type(t.get("files", []), STR_LIST) else []:
            if not (repo_root / path).exists():
                warnings.append(f"{label}: files path {path!r} {MISSING_FILES_SUFFIX}")

    errors += _duplicates(tasks)
    errors += [f"blockedBy cycle: {' -> '.join(c + c[:1])}" for c in graph.find_cycles(blocked_by)]

    closure = graph.blockers_closure(blocked_by)
    open_tasks = [t for t in tasks
                  if t.get("status") in OPEN_STATUSES and isinstance(t.get("id"), str)]
    for a, b, path in graph.file_overlaps(open_tasks):
        if b not in closure.get(a, ()) and a not in closure.get(b, ()):
            warnings.append(graph.overlap_warning(a, b, path))
    return errors, warnings


def _entry_errors(tasks: list[dict], config: Config) -> list[str]:
    """What seed/add/update refuse: ill-typed fields, bad enums, a mode requires forces."""
    errors = []
    for n, t in enumerate(tasks):
        label = _label(t, n)
        errors += _field_errors(t, label, config)
        forcing = _mode_conflict(t, config)
        if forcing:
            errors.append(f"{label}: requires {forcing} needs mode 'foreground', not 'background'")
    return errors


# --- writes -------------------------------------------------------------------------------


ADD_CASES_HINT = "ws add can't state cases: give the task as JSON to `ws seed <json>`"


def logged_decisions(project, ws: dict) -> set[str]:
    """The ids in the workstream's DECISIONS.md; none when it has no log."""
    from workstream import decisions  # decisions imports this module
    log = project.folder(ws) / "DECISIONS.md"
    return {e["id"] for e in decisions.parse(log.read_text())} if log.exists() else set()


def check_new(existing: list[dict], added: list[dict], project, ws: dict) -> list[str]:
    """What adding `added` (normalized) to `existing` introduces, as errors: validate_tasks
    errors the queue didn't have before, a new id without the workstream's prefix, a new task
    missing_cases names on a tier in REQUIREMENT_TIERS, and a new task that isn't todo. An
    error the queue already had is left alone, so an old problem doesn't block an addition."""
    tier = ws.get("tier", "standard")
    known = logged_decisions(project, ws)
    before, _ = validate_tasks(existing, project.root, project.config, tier, known)
    after, _ = validate_tasks(existing + added, project.root, project.config, tier, known)
    old = set(before)
    errors = [e for e in after if e not in old]
    prefix = ws.get("taskPrefix")
    for n, t in enumerate(added, len(existing)):
        label = _label(t, n)
        if prefix and not str(t.get("id", "")).startswith(prefix):
            errors.append(f"{label}: lacks the prefix {prefix!r}")
        if tier in REQUIREMENT_TIERS and missing_cases(t, project.config):
            errors.append(missing_cases_message(t, label))
        if t.get("status") != "todo":
            errors.append(f"{label}: a new task must be todo, not {t.get('status')!r} "
                          "(`ws claim` starts one, `ws settle` lands one)")
    return errors


def seed(path: Path, new_tasks: object, config: Config, *, project=None,
         ws: dict | None = None, added_by: str | None = None) -> int:
    """Bulk-load task objects; all-or-nothing. Returns how many the queue now holds. Given the
    project and workstream, the tasks must also pass check_new and each records `added_by`."""
    data = load(path, config)
    if not isinstance(new_tasks, list) or not all(isinstance(t, dict) for t in new_tasks):
        raise WsError("seed must be a JSON array of task objects")
    if added_by:
        new_tasks = [{**t, "addedBy": added_by} for t in new_tasks]
    new_tasks = [normalize_task(t, config) for t in new_tasks]
    problems = _entry_errors(new_tasks, config)
    if problems:
        raise WsError("seed has invalid tasks:\n" + "\n".join(problems))
    existing = {t["id"] for t in data["tasks"]}
    for t in new_tasks:
        if t["id"] in existing:
            raise WsError(f"task id {t['id']!r} already present in {path}")
    if project is not None:
        problems = check_new(data["tasks"], new_tasks, project, ws or {})
        if problems:
            raise WsError("seed has task problems:\n" + "\n".join(f"  - {p}" for p in problems))
    data["tasks"].extend(new_tasks)
    problems = _duplicates(data["tasks"])
    if problems:
        raise WsError("seed introduces integrity problems:\n" + "\n".join(problems))
    data["updated"] = today()
    save(path, data)
    return len(data["tasks"])


def add(path: Path, fields: dict, project, ws: dict, added_by: str | None = None) -> dict:
    """Append one task, refused if check_new finds a problem it introduces."""
    config = project.config
    data = load(path, config)
    if any(t["id"] == fields["id"] for t in data["tasks"]):
        raise WsError(f"task id {fields['id']!r} already exists")
    if any(t["priority"] == fields["priority"] for t in data["tasks"]):
        raise WsError(f"priority {fields['priority']} already used by another task")
    task = normalize_task({**fields, "addedBy": added_by} if added_by else fields, config)
    problems = _entry_errors([task], config)
    if problems:
        raise WsError("\n".join(problems))
    problems = check_new(data["tasks"], [task], project, ws)
    if any(p.endswith(MISSING_CASES_SUFFIX) for p in problems):
        problems.append(ADD_CASES_HINT)
    if problems:
        raise WsError("\n".join(problems))
    data["tasks"].append(task)
    data["updated"] = today()
    save(path, data)
    return task


def update(path: Path, task_id: str, config: Config, *, status: str | None = None,
           commit: str | None = None, notes: str | None = None,
           requires: list[str] | None = None, mode: str | None = None,
           release_impact: str | None = None, verify: list[str] | None = None,
           verification: dict | None = None, blocked_reason: str | None = None) -> dict:
    data = load(path, config)
    task = find_task(data, task_id)
    if status is not None:
        if status not in STATUS_VALUES:
            raise WsError(f"status must be one of {list(STATUS_VALUES)}")
        if status == "done" and not (commit or task.get("commit")):
            raise WsError(f"{task_id} has no commit; mark it done with --commit <merge-hash>")
        task["status"] = status
        if status == "in-progress" and not task.get("startedAt"):
            task["startedAt"] = now_iso()
        if status == "done" and not task.get("completedAt"):
            task["completedAt"] = now_iso()
        if status != "blocked":
            task["blockedReason"] = None
    if blocked_reason is not None:
        task["blockedReason"] = blocked_reason
    if commit is not None:
        task["commit"] = commit
    if notes is not None:
        task["notes"] = notes
    if requires is not None:
        task["requires"] = requires
        if mode is None and _mode_conflict(task, config):
            task["mode"] = "foreground"  # raised, never lowered: foreground may have other reasons
    if mode is not None:
        task["mode"] = mode
    if release_impact is not None:
        task["releaseImpact"] = release_impact
    if verify is not None:
        task["verify"] = verify
    if verification is not None:
        task["verification"] = verification
    problems = _entry_errors([task], config)
    if problems:
        raise WsError("\n".join(problems))
    data["updated"] = today()
    save(path, data)
    return task


def _split_marks(text: str) -> tuple[str, list[str]]:
    """Text without the marks at its end, and those marks. A correction may paste the old text."""
    found = MARKS_AT_END_RE.search(text)
    return (text[:found.start()].strip(), found[1].split(", ")) if found else (text.strip(), [])


def _marked(old: str, new: str, because: str) -> str:
    """The new text with every decision that has changed this so far. A decision already named
    keeps its place, so repeating a correction writes the same bytes."""
    text, own = _split_marks(new)
    return f"{text} (changed by {', '.join(_unique([*_split_marks(old)[1], *own, because]))})"


def marks(task: dict) -> set[str]:
    """The decisions a task's summary, acceptance and cases say changed them."""
    texts = [task.get("summary") or "", *map(acceptance_text, task.get("acceptance", [])),
             *(text for _, _, text in cases(task))]
    return {mark for text in texts for found in MARKS_RE.findall(text) for mark in found.split(", ")}


def correct_acceptance(path: Path, task_id: str, number: str, text: str, because: str,
                       config: Config, expect: str | None = None) -> dict:
    """Replace one acceptance item, naming the decision that changed it. Its position and kind
    stay, since evidence pairs with acceptance by number. Its `expect` goes unless a new one is
    given: the old literal belonged to the old text, and keeping it could leave the corrected item
    impossible to pass."""
    data = load(path, config)
    task = find_task(data, task_id)
    if task.get("status") not in OPEN_STATUSES:
        raise WsError(f"{task_id} is {task.get('status')}: its acceptance stays as it was")
    if not _split_marks(text)[0]:
        raise WsError("--acceptance needs the item's new text")
    items = task["acceptance"]
    if not number.isdecimal() or not 1 <= int(number) <= len(items):
        raise WsError(f"{task_id} has no acceptance item {number}: it has {len(items)}")
    index = int(number) - 1
    item = items[index]
    corrected = _marked(item["text"] if isinstance(item, dict) else item, text, because)
    if isinstance(item, dict):
        items[index]["text"] = corrected
        items[index].pop("expect", None)
    else:
        items[index] = corrected
    if expect is not None:
        if isinstance(items[index], str):
            items[index] = {"text": corrected}
        items[index]["expect"] = expect
        errors = _expect_errors(task, task_id)
        if errors:
            raise WsError("; ".join(errors))
    data["updated"] = today()
    save(path, data)
    return task


def correct_case(path: Path, task_id: str, case_id: str, text: str, because: str, config: Config,
                 number: str | None = None) -> dict:
    """Replace one case's text, naming the decision that changed it, or with `number` add a new
    case to that acceptance item. A case keeps its id, since evidence links to it by id."""
    data = load(path, config)
    task = find_task(data, task_id)
    if task.get("status") not in OPEN_STATUSES:
        raise WsError(f"{task_id} is {task.get('status')}: its cases stay as they were")
    if not _split_marks(text)[0]:
        raise WsError("--case needs the case's text")
    items = task["acceptance"]
    found = next((c for item in items if isinstance(item, dict)
                  and isinstance(item.get("cases"), list)
                  for c in item["cases"] if isinstance(c, dict) and c.get("id") == case_id), None)
    if number is None:
        if found is None:
            raise WsError(f"{task_id} has no case {case_id}: --item <n> adds one")
        old = found.get("case")
        found["case"] = _marked(old if isinstance(old, str) else "", text, because)
    else:
        if found is not None:
            raise WsError(f"{task_id} already has case {case_id}: without --item, --case corrects it")
        if not config.case_command:
            raise WsError("the project has no [cases] command to run a case's test with")
        if not number.isdecimal() or not 1 <= int(number) <= len(items):
            raise WsError(f"{task_id} has no acceptance item {number}: it has {len(items)}")
        index = int(number) - 1
        if isinstance(items[index], str):
            items[index] = {"text": items[index]}
        new = {"id": case_id, "case": _marked("", text, because)}
        held = items[index].get("cases", [])
        # a malformed list stays as it is, for _case_errors to name
        items[index]["cases"] = [*held, new] if isinstance(held, list) else held
    errors = _case_errors(task, task_id)
    if errors:
        raise WsError("; ".join(errors))
    data["updated"] = today()
    save(path, data)
    return task


def correct_summary(path: Path, task_id: str, text: str, because: str, config: Config) -> dict:
    """Replace a task's summary, naming the decision that changed it."""
    data = load(path, config)
    task = find_task(data, task_id)
    if task.get("status") not in OPEN_STATUSES:
        raise WsError(f"{task_id} is {task.get('status')}: its summary stays as it was")
    if not _split_marks(text)[0]:
        raise WsError("--summary needs the new text")
    task["summary"] = _marked(task.get("summary") or "", text, because)
    data["updated"] = today()
    save(path, data)
    return task


def add_files(path: Path, task_id: str, paths: list[str], because: str, config: Config) -> dict:
    """Widen an open task's `files` with paths, folders or globs, keeping those it has. The
    decision is named by the caller's commit and in DECISIONS.md: `files` holds paths only."""
    data = load(path, config)
    task = find_task(data, task_id)
    if task.get("status") not in OPEN_STATUSES:
        raise WsError(f"{task_id} is {task.get('status')}: its files stay as they were")
    wanted = [p.strip() for p in paths]
    if not wanted or not all(wanted):
        raise WsError("--files needs a path, folder or glob")
    task["files"] = _unique([*task.get("files", []), *wanted])
    data["updated"] = today()
    save(path, data)
    return task


def _unique(ids: list[str]) -> list[str]:
    return list(dict.fromkeys(ids))


def claim(path: Path, ids: list[str], base: str, by: str | None, config: Config) -> list[str]:
    """Start a batch: all-or-nothing, so a refused claim leaves the queue untouched."""
    data = load(path, config)
    if not base.strip():
        raise WsError("--base must name the commit the claimed tasks start from")
    tasks = data["tasks"]
    known = {t["id"] for t in tasks}
    ready = {t["id"] for t in graph.actionable(tasks)}
    ids = _unique(ids)
    problems = [f"{i}: no such task" for i in ids if i not in known]
    problems += [f"{i}: not actionable ({graph.why_not_actionable(tasks, find_task(data, i))})"
                 for i in ids if i in known and i not in ready]
    if problems:
        raise WsError("claimed nothing:\n" + "\n".join(f"  - {p}" for p in problems))
    started = now_iso()
    for i in ids:
        task = find_task(data, i)
        task.update(status="in-progress", startedAt=started, baseCommit=base, claimedBy=by)
        task["branch"] = task.get("branch") or config.branch_for(i)
    data["updated"] = today()
    save(path, data)
    return ids


def batch_problems(rows: list[dict], ids: list[str]) -> list[str]:
    """Why these tasks shouldn't run together, or now. Each phase lands and goes green before
    anything builds on it, a foreground task needs the session to itself, and two workers on one
    file only find out at the merge, which goes for a task already in progress or blocked too."""
    chosen = [t for t in rows if t["id"] in set(ids)]
    problems = []
    phases = sorted({t["phase"] for t in chosen})
    if len(phases) > 1:
        problems.append(f"a batch is one phase; these span {phases}")
    foreground = [t["id"] for t in chosen if t["mode"] == "foreground"]
    if foreground and len(chosen) > 1:
        problems.append(f"foreground tasks run alone: {', '.join(foreground)}")
    problems += [f"{a} and {b} both name {path}: claim one now, or chain them with blockedBy"
                 for a, b, path in graph.file_overlaps(chosen)]
    status = {t["id"]: t["status"] for t in rows}
    problems += [f"{h['id']} shares {h['path']} with {h['by']}, which is {status[h['by']]}: "
                 f"land or unclaim {h['by']} first"
                 for h in graph.file_holds(chosen, rows)]
    return problems


def set_scope(path: Path, scope: dict, config: Config) -> None:
    data = load(path, config)
    data["scope"] = scope
    data["updated"] = today()
    save(path, data)


def set_plan(path: Path, record: dict, config: Config) -> None:
    """Record who approved the plan seeded from, when, and the hash of the PLAN.md written."""
    data = load(path, config)
    data["plan"] = record
    data["updated"] = today()
    save(path, data)


def unclaim(path: Path, ids: list[str], config: Config) -> list[str]:
    """Put started tasks back in the queue: todo, with startedAt, the claim and any block cleared."""
    data = load(path, config)
    known = {t["id"] for t in data["tasks"]}
    ids = _unique(ids)
    problems = [f"{i}: no such task" for i in ids if i not in known]
    problems += [
        f"{i}: status is {find_task(data, i)['status']}, not {' or '.join(UNCLAIMABLE_STATUSES)}"
        for i in ids if i in known and find_task(data, i)["status"] not in UNCLAIMABLE_STATUSES]
    if problems:
        raise WsError("unclaimed nothing:\n" + "\n".join(f"  - {p}" for p in problems))
    for i in ids:
        find_task(data, i).update(status="todo", startedAt=None, baseCommit=None, claimedBy=None,
                                  blockedReason=None)
    data["updated"] = today()
    save(path, data)
    return ids


def reset_plan(data: dict, ids: list[str] | None, cascade: bool) -> list[str]:
    """The ids `reset` would change: all of them, or these and, with cascade, their dependents.
    A task already pristine is left out."""
    tasks = data["tasks"]
    if not ids:
        chosen = [t["id"] for t in tasks]
    else:
        chosen = []
        for i in ids:
            find_task(data, i)
            chosen.append(i)
            if cascade:
                chosen += graph.dependents(tasks, i)
    chosen = _unique(chosen)
    return [i for i in chosen
            if (t := find_task(data, i))["status"] != "todo"
            or any(t.get(f) for f in RUNTIME_FIELDS)]


def reset(path: Path, ids: list[str] | None, cascade: bool, config: Config) -> list[str]:
    """Replay: back to todo with run-time state cleared. Task definitions are never touched."""
    data = load(path, config)
    changed = reset_plan(data, ids, cascade)
    for i in changed:
        find_task(data, i).update(status="todo", **{f: None for f in RUNTIME_FIELDS})
    if changed:
        data["updated"] = today()
        save(path, data)
    return changed
