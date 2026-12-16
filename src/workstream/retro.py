"""`ws retro -w <id>`: what a workstream left behind for a retrospective, grouped by source.

It reads only. Each entry names its task. Some of it isn't stored where you'd expect: a task's
blocked reason is cleared when it lands, so blocked reasons come from PROGRESS.md; a refused
settle is never committed, so refusals come from the log settle keeps in the runs dir, which is
local to this machine; a decision a task proposed is a DECISIONS.md entry whose author is a task
id. Briefs are rendered as they would render now, without the plan sections they cite, against
the brief limit `ws audit` uses.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from workstream import audit, brief, decisions, evidence, gitutil, tasks, verify
from workstream.project import Project

SOURCES = ("gotchas", "blocked", "decisions", "refusals", "briefs")
HEADINGS = {"gotchas": "Gotchas and follow-ups", "blocked": "Blocked reasons",
            "decisions": "Decisions proposed by tasks", "refusals": "Settle refusals",
            "briefs": "Briefs over budget"}
REFUSALS_DIR = "_settle"
REFUSALS_FILE = "refusals.jsonl"
_BLOCKED_RE = re.compile(r"^## [^\n]*?: (\S+) blocked[ \t]*\n(.*?)(?=^## |\Z)",
                         re.MULTILINE | re.DOTALL)
_EVIDENCE_ON_RE = re.compile(r"\.?\s*Evidence on `[^`]*`\.?\s*\Z")


def refusals_path(project: Project, ws_id: str) -> Path:
    """Where settle logs what it refused: under the runs dir, never committed."""
    return verify.runs_dir(project, ws_id, REFUSALS_DIR) / REFUSALS_FILE


def log_refusals(project: Project, ws_id: str, entries: list[dict]) -> None:
    """Append each {task, why, gates, date} as one JSON line."""
    if not entries:
        return
    path = refusals_path(project, ws_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as out:
        for entry in entries:
            out.write(json.dumps(entry) + "\n")


def _is_none(text: str) -> bool:
    return not text.strip() or text.strip().rstrip(".").strip().lower() == "none"


def _evidence(project: Project, ws: dict, task: dict) -> str | None:
    """The file as the integration checkout has it, else as the task's branch has it."""
    text = evidence.read_at(project, ws, task["id"], None)
    if text is not None:
        return text
    branch = task.get("branch") or project.config.branch_for(task["id"])
    if branch.startswith("-") or not gitutil.branch_exists(project.root, branch):
        return None
    return evidence.read_at(project, ws, task["id"], branch)


def _gotchas(project: Project, ws: dict, rows: list[dict]) -> list[dict]:
    found = []
    for task in rows:
        text = _evidence(project, ws, task)
        gotchas = evidence.parse(text)["gotchas"] if text else ""
        if not _is_none(gotchas):
            found.append({"task": task["id"], "text": gotchas.strip()})
    return found


def _blocked(project: Project, ws: dict) -> list[dict]:
    path = project.folder(ws) / "PROGRESS.md"
    if not path.exists():
        return []
    return [{"task": m[1], "text": _EVIDENCE_ON_RE.sub("", m[2].strip()).strip()}
            for m in _BLOCKED_RE.finditer(path.read_text())]


def _decisions(project: Project, ws: dict, rows: list[dict]) -> list[dict]:
    path = project.folder(ws) / "DECISIONS.md"
    if not path.exists():
        return []
    ids = {t["id"] for t in rows}
    return [{"task": e["who"], "text": f"{e['id']}: {e['title']}"}
            for e in decisions.parse(path.read_text()) if e["who"] in ids]


def _refusals(project: Project, ws: dict) -> list[dict]:
    path = refusals_path(project, ws["id"])
    if not path.exists():
        return []
    found = []
    for line in path.read_text().splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if not isinstance(entry, dict) or "task" not in entry:
            continue
        gates = "; ".join(f"{g.get('name')}: {g.get('detail')}" if g.get("detail")
                          else str(g.get("name")) for g in entry.get("gates") or [])
        text = f"{entry.get('date', '?')}: {entry.get('why', '')}" + (f" ({gates})" if gates else "")
        found.append({"task": entry["task"], "text": text})
    return found


def _briefs(project: Project, ws: dict, data: dict) -> list[dict]:
    found = []
    for task in data["tasks"]:
        text = brief.render(project, ws, task, data["tasks"], scope=data.get("scope"),
                            cited=False)
        used = audit.tokens(text)
        if used > audit.BRIEF_BUDGET:
            found.append({"task": task["id"], "tokens": used, "budget": audit.BRIEF_BUDGET})
    return found


def digest(project: Project, ws: dict) -> dict:
    """{workstream, gotchas, blocked, decisions, refusals, briefs}: each a list of {task, text},
    briefs {task, tokens, budget}."""
    path = project.tasks_path(ws)
    data = tasks.load(path, project.config) if path.exists() else {"tasks": []}
    rows = data["tasks"]
    return {"workstream": ws["id"], "gotchas": _gotchas(project, ws, rows),
            "blocked": _blocked(project, ws), "decisions": _decisions(project, ws, rows),
            "refusals": _refusals(project, ws), "briefs": _briefs(project, ws, data)}


def format_digest(found: dict) -> list[str]:
    lines = [f"# Retro digest: {found['workstream']}"]
    for source in SOURCES:
        lines += ["", f"## {HEADINGS[source]}", ""]
        entries = found[source]
        if not entries:
            lines.append("none")
        for entry in entries:
            if source == "briefs":
                lines.append(f"- {entry['task']}: {entry['tokens']} tokens of {entry['budget']}")
                continue
            body = entry["text"].splitlines() or [""]
            lines.append(f"- {entry['task']}: {body[0]}")
            lines += [f"  {line}" if line else "" for line in body[1:]]
    lines += ["", "Refusals are those settle recorded on this machine (its runs dir, never "
                  "committed). Briefs are rendered as they would render now, without cited plan "
                  "sections."]
    return lines
