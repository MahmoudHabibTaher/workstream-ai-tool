"""Reading a plan: sections by the id their heading starts with, and `seed --from-plan`.

A plan is written once, in plan mode, then used three ways: as PLAN.md, as the queue, and in
each worker's brief. Writing it again for each of those is 20-35 KB of model output for
nothing, so an approved plan carries its tasks in a fenced block and the CLI splits it:

    ```json ws-tasks
    [{"id": "T-01", "phase": 1, "priority": 10, "title": "..."}]
    ```

The block may instead be `{"scope": {...}, "tasks": [...]}`, adding the workstream's boundary,
which every brief then shows. An optional ```text ws-decisions``` block holds what the user decided while the plan was
discussed. It becomes the first entry in DECISIONS.md. Neither block stays in PLAN.md.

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
SLOT_RE = r"\{\{%s[^}]*\}\}"
PLACEHOLDER = "{{"
SCOPE_KEYS = {"inScope", "outOfScope", "rule"}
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
# Tiers on which a plan must state requirements and cite every one.
REQUIREMENT_TIERS = ("standard", "full")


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


def coverage_problems(body: str, new_tasks: list[dict], tier: str) -> tuple[list[str], list[str]]:
    """(errors, warnings) for the plan's sections no new task cites in findings. On a tier
    in REQUIREMENT_TIERS a plan without requirements, or with one uncited, is an error;
    an uncited trap or design only warns."""
    cited = {str(ref).split(":")[0].strip() for t in new_tasks
             if isinstance(t.get("findings"), list) for ref in t["findings"]}
    errors: list[str] = []
    warnings: list[str] = []
    requirements = section_ids(body, REQUIREMENT_ID)
    strict = tier in REQUIREMENT_TIERS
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
        if name not in (TASKS_BLOCK, DECISIONS_BLOCK):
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


def parse_plan(text: str) -> tuple[str, list[dict], str, dict | None]:
    """(plan body, task objects, the user's decisions, scope) from an approved plan."""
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
    return body, new_tasks, blocks.get(DECISIONS_BLOCK, "").strip(), scope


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
    body, new_tasks, user_decisions, scope = parse_plan(text)
    if PLACEHOLDER in body:
        raise WsError("the plan still has a {{...}} placeholder")
    queue_path = project.tasks_path(ws)
    existing = tasks.load(queue_path, project.config)["tasks"]
    candidate = existing + [tasks.normalize_task(t, project.config) for t in new_tasks]
    errors, warnings = tasks.validate_tasks(candidate, project.root, project.config)
    prefix = ws.get("taskPrefix")
    errors += [f"{t['id']}: lacks the prefix {prefix!r}" for t in new_tasks
               if prefix and not str(t.get("id", "")).startswith(prefix)]
    coverage_errors, coverage_warnings = coverage_problems(body, new_tasks,
                                                           ws.get("tier", "standard"))
    errors += coverage_errors
    if errors:
        raise WsError("the plan's tasks have problems:\n" + "\n".join(f"  - {e}" for e in errors))
    tasks.seed(queue_path, new_tasks, project.config)
    if scope:
        tasks.set_scope(queue_path, scope, project.config)
    date = today()
    tasks.set_plan(queue_path, {"approvedBy": approved_by, "approvedAt": date,
                                "sha256": plan_hash(body)}, project.config)
    plan_path.write_text(body)
    decisions_path = folder / "DECISIONS.md"
    approval = approval_line(approved_by, date)
    if decisions_path.exists():
        _fill(decisions_path, {"SCOPE_DECISIONS": f"{user_decisions or NO_SCOPE_DECISIONS}"
                                                  f"\n\n{approval}"})
    elif user_decisions:
        decisions.append(decisions_path, [decisions.render_entry(
            1, date, decisions.USER, "scope approved", f"{user_decisions}\n\n{approval}")])
    rows = tasks.load(queue_path, project.config)["tasks"]
    _fill(folder / handoff.FILE_NAME, {"NEXT": " ".join(handoff.next_lines(rows)),
                                       "GOTCHAS": "None."})
    # Plans name files their tasks will create, so that warning would fire on nearly every line.
    warnings = [w for w in warnings if not w.endswith(tasks.MISSING_FILES_SUFFIX)]
    cited = citation_warning(body, rows)
    if cited:
        warnings.append(f"{ws.get('id', '?')}: {cited}")
    warnings += [f"{ws.get('id', '?')}: {w}" for w in coverage_warnings]
    return len(new_tasks), warnings
