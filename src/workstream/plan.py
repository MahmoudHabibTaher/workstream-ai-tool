"""Reading a plan: sections by the id their heading starts with, and `seed --from-plan`.

A plan is written once, in plan mode, then used three ways: as PLAN.md, as the queue, and in
each worker's brief. Writing it again for each of those is 20-35 KB of model output for
nothing, so an approved plan carries its tasks in a fenced block and the CLI splits it:

    ```json ws-tasks
    [{"id": "T-01", "phase": 1, "priority": 10, "title": "..."}]
    ```

The block may instead be `{"scope": {...}, "tasks": [...]}`, adding the workstream's boundary,
which every brief then shows. An optional ```text ws-decisions``` block holds what the user decided while the plan was
discussed. It becomes the first entry in DECISIONS.md. An optional ```text ws-open``` block holds
what is still for the user to settle, one `Q1: question` per line. Each question becomes an open
decision after D001, and a task that waits on one names it in `awaits`, rewritten at seed from
the Q id to the D id, with `needsUserDecision` set. Seed refuses a question no task awaits, a
task awaiting a question the block doesn't ask, and a `needsUserDecision` with nothing awaited.
No block stays in PLAN.md.

Seeding needs the approver's name. The queue keeps it as `plan` with the date and a hash of
the PLAN.md written, so `ws validate` can say when PLAN.md changed after approval.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterator
from dataclasses import dataclass

from workstream import decisions, handoff, tasks
from workstream.errors import Refused, WsError
from workstream.fsutil import today
from workstream.project import Project

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
FENCE_RE = re.compile(r"^(`{3,}|~{3,})\s*(.*?)\s*$")
TABLE_ROW_RE = re.compile(r"^\s*\|\s*((?:[^|\\]|\\.)*?)\s*(?:\||$)")
TABLE_ROW_LEVEL = 0  # no heading, so no level
TASKS_BLOCK = "ws-tasks"
DECISIONS_BLOCK = "ws-decisions"
OPEN_BLOCK = "ws-open"
QUESTION_RE = re.compile(r"^(Q\d+):\s*(\S.*?)\s*$")
SLOT_RE = r"\{\{%s[^}]*\}\}"
PLACEHOLDER = "{{"
SCOPE_KEYS = {"inScope", "outOfScope", "rule"}
PLANNER = "planner"  # who an open question's decision is from
NO_SCOPE_DECISIONS = "No scope decisions were recorded with the plan."
CHANGED_SINCE_APPROVAL = "PLAN.md changed since it was approved"


@dataclass(frozen=True)
class Section:
    level: int
    title: str
    text: str  # the heading line and the body, down to the next heading at this level or above


def _outside_fences(lines: list[str]) -> Iterator[tuple[int, str]]:
    """(line number, line) for each line that isn't in a code fence or a fence marker."""
    fence = ""
    for n, line in enumerate(lines):
        match = FENCE_RE.match(line)
        if match and (not fence or (match[1].startswith(fence) and not match[2])):
            fence = "" if fence else match[1]
            continue
        if not fence:
            yield n, line


def sections(text: str) -> list[Section]:
    """Every heading's section, in order. A `#` line inside a code fence isn't a heading."""
    lines = text.splitlines()
    heads = []
    for n, line in _outside_fences(lines):
        heading = HEADING_RE.match(line)
        if heading:
            heads.append((n, len(heading[1]), heading[2]))
    found = []
    for i, (start, level, title) in enumerate(heads):
        end = next((h[0] for h in heads[i + 1:] if h[1] <= level), len(lines))
        found.append(Section(level, title, "\n".join(lines[start:end]).rstrip()))
    return found


def find_section(text: str, ref: str) -> Section | None:
    """The section whose heading is ref, or starts with it as a whole word (`T3` finds
    `### T3: the cache lies`, and not `### T30: ...`). Failing a heading, a table row whose
    first cell starts with ref the same way, as a section holding only that row."""
    pattern = re.compile(rf"^{re.escape(ref)}(?=$|[\s:.,)-])")
    for section in sections(text):
        if pattern.match(section.title):
            return section
    for _, line in _outside_fences(text.splitlines()):
        row = TABLE_ROW_RE.match(line)
        if row and pattern.match(row[1]):
            return Section(TABLE_ROW_LEVEL, row[1], line.strip())
    return None


REQUIREMENT_ID = r"R\d+"
TRAP_ID = r"T\d+"
DESIGN_ID = r"D-[A-Z][A-Z0-9-]*"


def _id_at_start(pattern: str) -> re.Pattern:
    """An id matching pattern as a whole word at the start of a string: `D-1` and `R-01` don't
    match DESIGN_ID or REQUIREMENT_ID, and `R1` isn't read out of `R10` or `R1x`."""
    return re.compile(rf"^({pattern})(?![\w-])")


def section_ids(text: str, pattern: str) -> list[str]:
    """Ids matching pattern, in order and once each, that start a heading or a table row's
    first cell outside code fences."""
    start = _id_at_start(pattern)
    found: list[str] = []
    for _, line in _outside_fences(text.splitlines()):
        match = HEADING_RE.match(line) or TABLE_ROW_RE.match(line)
        cell = match and (match[2] if match.re is HEADING_RE else match[1])
        ref = cell and start.match(cell)
        if ref and ref[1] not in found:
            found.append(ref[1])
    return found


DESTINATION = "Destination"


def has_destination(body: str) -> bool:
    """Whether a plan has a `## Destination` section, which a decide map needs."""
    return any(s.level == 2 and s.title.strip() == DESTINATION for s in sections(body))


def coverage_problems(body: str, new_tasks: list[dict], tier: str) -> tuple[list[str], list[str]]:
    """(errors, warnings) for the plan's sections no new task cites in findings. On a tier
    in tasks.REQUIREMENT_TIERS a plan without requirements, or with one uncited, is an error;
    an uncited trap or design only warns."""
    cited = {str(ref).split(":")[0].strip() for t in new_tasks
             if isinstance(t.get("findings"), list) for ref in t["findings"]}
    errors: list[str] = []
    warnings: list[str] = []
    requirements = section_ids(body, REQUIREMENT_ID)
    strict = tier in tasks.REQUIREMENT_TIERS
    if strict and not requirements:
        errors.append(f"the plan states no requirements (### R1: ...); a {tier} plan needs "
                      "them, each cited by a task's findings")
    uncited = [r for r in requirements if r not in cited]
    if uncited:
        line = f"no task cites requirement {', '.join(uncited)} in its findings"
        (errors if strict else warnings).append(line)
    for kind, pattern in (("trap", TRAP_ID), ("design", DESIGN_ID)):
        loose = [ref for ref in section_ids(body, pattern) if ref not in cited]
        if loose:
            warnings.append(f"no task cites {kind} {', '.join(loose)} in its findings")
    return errors, warnings


def citation_warning(text: str, rows: list[dict]) -> str | None:
    """One line naming the refs open tasks cite and the plan doesn't have, None if there are
    none. A plan not written yet has no sections to miss."""
    if not text.strip() or PLACEHOLDER in text:
        return None
    cited = [ref for t in rows if t.get("status") in tasks.OPEN_STATUSES
             and isinstance(t.get("findings"), list)
             for ref in t["findings"] if isinstance(ref, str)]
    missing = [ref for ref in dict.fromkeys(cited) if find_section(text, ref) is None]
    if not missing:
        return None
    return f"open tasks cite what PLAN.md doesn't have: {', '.join(missing)}"


# `core/login#R2` (a feature's spec) or `core#RULE1` (an epic's). Not inside a path or a URL.
SPEC_REF_RE = re.compile(r"(?<![\w/.#-])([a-z][a-z0-9_-]*(?:/[a-z][a-z0-9_-]*)?)"
                         r"#((?:RULE|AC|TR|J|R)\d+)(?![\w-])")


def spec_refs(text: str) -> list[tuple[str, str, str]]:
    """(the whole ref, the epic or feature, the item id) for each spec ref in the text outside
    code fences, in order and once each."""
    found: dict[str, tuple[str, str, str]] = {}
    for _, line in _outside_fences(text.splitlines()):
        for match in SPEC_REF_RE.finditer(line):
            found.setdefault(match[0], (match[0], match[1], match[2]))
    return list(found.values())


def spec_ref_warnings(project: Project, ws: dict, text: str) -> list[str]:
    """A line for each `E/f#Rn` or `E#Rn` the plan cites that doesn't resolve to a heading in
    that spec, or whose epic or feature the workstream isn't linked to. These warn and never
    refuse: a spec can gain the item after the plan is approved."""
    refs = spec_refs(text)
    if not refs:
        return []
    from workstream import epics  # epics imports this module
    try:
        index = epics.load(project)
    except WsError as e:
        return [f"can't check the plan's spec refs: {e}"]
    ws_id = ws.get("id", "?")
    linked = {*(ws.get("epics") or []), *(ws.get("features") or [])}
    warnings = []
    for ref, target, item in refs:
        epic_id, feature_id = target.split("/", 1) if "/" in target else (target, None)
        try:
            epics.find(index, target)
        except WsError as e:
            warnings.append(f"the plan cites {ref}, which doesn't resolve: {e}")
            continue
        if target not in linked:
            flag = "--feature" if feature_id else "--epic"
            warnings.append(f"the plan cites {ref}, but {ws_id} isn't linked to {target} "
                            f"(`ws link -w {ws_id} {flag} {target}`)")
        path = epics.spec_path(project, epic_id, feature_id)
        rel = project.rel(path)
        if not path.exists():
            warnings.append(f"the plan cites {ref}, which doesn't resolve: {rel} is missing")
        elif find_section(path.read_text(), item) is None:
            warnings.append(f"the plan cites {ref}, which doesn't resolve: {rel} has no {item}")
    return warnings


def split_blocks(text: str) -> tuple[str, dict[str, str]]:
    """(the text without its ws- blocks, {block name: body}). Refuses an unclosed or repeated
    block rather than seed half a plan."""
    kept: list[str] = []
    blocks: dict[str, str] = {}
    lines = text.splitlines()
    n = 0
    fence = ""
    while n < len(lines):
        line = lines[n]
        match = FENCE_RE.match(line)
        if fence:
            if match and match[1].startswith(fence) and not match[2]:
                fence = ""
            kept.append(line)
            n += 1
            continue
        if not match:
            kept.append(line)
            n += 1
            continue
        name = next((word for word in match[2].split() if word.startswith("ws-")), None)
        if name is None:
            fence = match[1]
            kept.append(line)
            n += 1
            continue
        if name not in (TASKS_BLOCK, DECISIONS_BLOCK, OPEN_BLOCK):
            raise WsError(f"unknown plan block {name!r}")
        if name in blocks:
            raise WsError(f"the plan has two {name} blocks")
        end = next((m for m in range(n + 1, len(lines))
                    if lines[m].strip() == match[1]), None)
        if end is None:
            raise WsError(f"the {name} block is never closed")
        blocks[name] = "\n".join(lines[n + 1:end])
        n = end + 1
    return "\n".join(kept).strip() + "\n", blocks


def parse_questions(block: str) -> list[tuple[str, str]]:
    """[(Q id, question)] from a ws-open block, in order. Refuses a line that isn't
    `Qn: question` and a Q id asked twice."""
    questions: list[tuple[str, str]] = []
    for line in block.splitlines():
        if not line.strip():
            continue
        match = QUESTION_RE.match(line.strip())
        if not match:
            raise WsError(f"the {OPEN_BLOCK} block's lines must read `Q1: question`, not {line.strip()!r}")
        if any(q == match[1] for q, _ in questions):
            raise WsError(f"the {OPEN_BLOCK} block asks {match[1]} twice")
        questions.append((match[1], match[2]))
    return questions


def parse_plan(text: str) -> tuple[str, list[dict], str, dict | None, list[tuple[str, str]]]:
    """(plan body, task objects, the user's decisions, scope, open questions) from an approved
    plan."""
    body, blocks = split_blocks(text)
    if TASKS_BLOCK not in blocks:
        raise WsError(f"the plan has no ```json {TASKS_BLOCK}``` block")
    try:
        new_tasks = json.loads(blocks[TASKS_BLOCK])
    except json.JSONDecodeError as e:
        raise WsError(f"the {TASKS_BLOCK} block is not valid JSON: {e}") from None
    scope = None
    if isinstance(new_tasks, dict):
        scope = new_tasks.get("scope")
        new_tasks = new_tasks.get("tasks")
    if scope is not None and (not isinstance(scope, dict) or set(scope) - SCOPE_KEYS):
        raise WsError(f"scope may only hold {', '.join(sorted(SCOPE_KEYS))}")
    if not isinstance(new_tasks, list) or not new_tasks \
            or not all(isinstance(t, dict) for t in new_tasks):
        raise WsError(f"the {TASKS_BLOCK} block must be a non-empty array of task objects")
    return (body, new_tasks, blocks.get(DECISIONS_BLOCK, "").strip(), scope,
            parse_questions(blocks.get(OPEN_BLOCK, "")))


def awaits_problems(new_tasks: list[dict], questions: list[tuple[str, str]]) -> list[str]:
    """What seed refuses about open questions: one no task awaits, a task awaiting one the
    ws-open block doesn't ask, and a task needing the user's decision with nothing awaited."""
    asked = [q for q, _ in questions]
    awaited: set[str] = set()
    errors: list[str] = []
    for n, t in enumerate(new_tasks):
        label = t.get("id") if isinstance(t.get("id"), str) else f"task #{n}"
        awaits = t.get("awaits", [])
        if not tasks.is_type(awaits, tasks.STR_LIST):
            continue  # validate_tasks names the type
        for ref in awaits:
            if ref in asked:
                awaited.add(ref)
            else:
                errors.append(f"{label}: awaits {ref}, which the {OPEN_BLOCK} block doesn't ask")
        if t.get("needsUserDecision") is True and not awaits:
            errors.append(f"{label}: needsUserDecision with nothing in awaits; name the "
                          f"{OPEN_BLOCK} question it waits on")
    errors += [f"no task awaits open question {q}" for q in asked if q not in awaited]
    return errors


def _await_decisions(new_tasks: list[dict], numbers: dict[str, str]) -> list[dict]:
    """The tasks with awaits rewritten from Q to D ids, and needsUserDecision set wherever a
    task awaits something."""
    rewritten = []
    for t in new_tasks:
        awaits = [numbers[q] for q in t.get("awaits", [])]
        rewritten.append({**t, "awaits": awaits, "needsUserDecision": True} if awaits else t)
    return rewritten


def plan_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def approval_line(who: str, date: str) -> str:
    return f"Approved by {who} on {date}."


def approval_warning(plan_text: str, record: object) -> str | None:
    """The warning when PLAN.md no longer matches the hash approved with it. A queue with no
    approval record, as every queue seeded before approvals were kept has, gets none."""
    if not isinstance(record, dict) or not isinstance(record.get("sha256"), str):
        return None
    return None if plan_hash(plan_text) == record["sha256"] else CHANGED_SINCE_APPROVAL


def _fill(path, slots: dict[str, str]) -> None:
    if not path.exists():
        return
    text = path.read_text()
    for slot, value in slots.items():
        text = re.sub(SLOT_RE % slot, lambda _: value, text)
    path.write_text(text)


def seed_from_plan(project: Project, ws: dict, text: str, approved_by: str | None,
                   force: bool = False) -> tuple[int, list[str]]:
    """Split an approved plan into PLAN.md, the queue and the first decision, all or nothing.
    Returns (tasks added, warnings). A plan is immutable once approved, so a PLAN.md already
    written is refused without force. Who approved it is required, and recorded in the queue
    and at the end of D001."""
    if not approved_by or not approved_by.strip():
        raise Refused("seeding from a plan needs --approved-by WHO: the person who approved it")
    approved_by = approved_by.strip()
    folder = project.folder(ws)
    plan_path = folder / "PLAN.md"
    if plan_path.exists() and PLACEHOLDER not in plan_path.read_text() and not force:
        raise Refused(f"{project.rel(plan_path)} is already written; a plan is immutable once "
                      "approved (a change belongs in DECISIONS.md, --force overrides)")
    body, new_tasks, user_decisions, scope, questions = parse_plan(text)
    if PLACEHOLDER in body:
        raise WsError("the plan still has a {{...}} placeholder")
    tier = ws.get("tier", "standard")
    if tier == tasks.DECIDE_TIER and not has_destination(body):
        raise WsError(f"a decide plan needs a `## {DESTINATION}` section: where the map leads")
    queue_path = project.tasks_path(ws)
    existing = tasks.load(queue_path, project.config)["tasks"]
    added = [tasks.normalize_task(t, project.config) for t in new_tasks]
    candidate = existing + added
    # A decide map's tickets are validated as tickets; every other tier as before, as standard.
    errors, warnings = tasks.validate_tasks(
        candidate, project.root, project.config,
        tier if tier == tasks.DECIDE_TIER else "standard")
    prefix = ws.get("taskPrefix")
    errors += [f"{t['id']}: lacks the prefix {prefix!r}" for t in new_tasks
               if prefix and not str(t.get("id", "")).startswith(prefix)]
    if tier in tasks.REQUIREMENT_TIERS:
        errors += [tasks.missing_cases_message(t, str(t.get("id", "?"))) for t in added
                   if tasks.missing_cases(t, project.config)]
    coverage_errors, coverage_warnings = coverage_problems(body, new_tasks, tier)
    errors += coverage_errors
    errors += awaits_problems(new_tasks, questions)
    if errors:
        raise WsError("the plan's tasks have problems:\n" + "\n".join(f"  - {e}" for e in errors))
    decisions_path = folder / "DECISIONS.md"
    first = 2  # D001 is the scope decision, written below when it isn't already there
    if decisions_path.exists():
        first = max(first, decisions.next_number(decisions.parse(decisions_path.read_text())))
    numbers = {q: f"D{first + i:03d}" for i, (q, _) in enumerate(questions)}
    new_tasks = _await_decisions(new_tasks, numbers)
    tasks.seed(queue_path, new_tasks, project.config)
    if scope:
        tasks.set_scope(queue_path, scope, project.config)
    date = today()
    tasks.set_plan(queue_path, {"approvedBy": approved_by, "approvedAt": date,
                                "sha256": plan_hash(body)}, project.config)
    plan_path.write_text(body)
    approval = approval_line(approved_by, date)
    if decisions_path.exists():
        _fill(decisions_path, {"SCOPE_DECISIONS": f"{user_decisions or NO_SCOPE_DECISIONS}"
                                                  f"\n\n{approval}"})
    elif user_decisions or questions:
        decisions.append(decisions_path, [decisions.render_entry(
            1, date, decisions.USER, "scope approved",
            f"{user_decisions or NO_SCOPE_DECISIONS}\n\n{approval}")])
    if questions:
        decisions.append(decisions_path, [decisions.render_entry(
            first + i, date, PLANNER, question,
            f"Asked in the plan as {q}. {decisions.OPEN_MARK}") for i, (q, question) in enumerate(questions)])
    rows = tasks.load(queue_path, project.config)["tasks"]
    _fill(folder / handoff.FILE_NAME, {"NEXT": " ".join(handoff.next_lines(rows)),
                                       "GOTCHAS": "None."})
    # Plans name files their tasks will create, so that warning would fire on nearly every line.
    # Missing cases are refused above, and validate_tasks is told no tier here but decide: a lite
    # plan is exempt.
    warnings = [w for w in warnings
                if not w.endswith((tasks.MISSING_FILES_SUFFIX, tasks.MISSING_CASES_SUFFIX))]
    cited = citation_warning(body, rows)
    if cited:
        warnings.append(f"{ws.get('id', '?')}: {cited}")
    warnings += [f"{ws.get('id', '?')}: {w}" for w in coverage_warnings]
    warnings += [f"{ws.get('id', '?')}: {w}" for w in spec_ref_warnings(project, ws, body)]
    return len(new_tasks), warnings
