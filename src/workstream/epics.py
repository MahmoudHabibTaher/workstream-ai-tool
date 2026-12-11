"""Epics and features: project-level specs that workstreams link to.

Each one is a Markdown spec with fixed sections, and the index beside them is the one place
its status lives (front matter in the spec would drift, because people edit specs):

    <epics dir>/epics.json
    {
      "schemaVersion": 1, "updated": "YYYY-MM-DD",
      "epics": [{
        "id": str, "title": str, "summary": str, "status": str, "created": "YYYY-MM-DD",
        "features": [{"id": str, "title": str, "summary": str, "status": str,
                      "created": "YYYY-MM-DD"}, ...]
      }, ...]
    }
    <epics dir>/<epic>/EPIC.md        the epic's spec
    <epics dir>/<epic>/<feature>.md   each feature's spec

A feature's ref is `<epic>/<feature>`. Ids follow the workstream id rule. No worker branch
writes any of this, and only `ws close` marks a feature done. Which workstreams implement what
lives on their registry rows (`epics`, `features`), never here.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from workstream import plan, registry
from workstream.errors import Refused, WsError
from workstream.fsutil import today, write_json
from workstream.project import TEMPLATES_DIR, Project

SCHEMA_VERSION = 1
INDEX_NAME = "epics.json"
EPIC_FILE = "EPIC.md"
FEATURE_TEMPLATE = "FEATURE.md"
STATUS_VALUES = ("proposed", "planned", "done", "dropped")
OPEN_STATUSES = ("proposed", "planned")
# The statuses a spec must be written out by: proposed is a stub, dropped is no promise.
FILLED_STATUSES = ("planned", "done")
EPIC_SECTIONS = ("Description", "Acceptance criteria", "Rules")
FEATURE_SECTIONS = ("Description", "User journeys", "Acceptance criteria",
                    "Functional requirements", "Technical requirements", "Rules")
# The shape every spec had before the per-kind ones; a spec in it still passes.
LEGACY_SECTIONS = ("Description", "Requirements", "Acceptance criteria", "Rules")
# A heading starting with one of these is a numbered item, unique within its spec.
# RULE before R and TR before R, so the longer prefix wins.
SPEC_ID_RE = re.compile(r"^((?:RULE|AC|TR|J|R)\d+)(?![\w-])")
ROW_KEYS = ("id", "title", "summary", "status", "created")
ONLY_CLOSE = "only ws close marks a feature done"
# registry.ID_RE in words; parse_ref's refusal and the snapshot's idRule both use it.
ID_RULE = "ids are lower-case letters, digits, - or _, starting with a letter"


def folder(project: Project) -> Path:
    return project.inside(project.config.epics_dir)


def index_path(project: Project) -> Path:
    return folder(project) / INDEX_NAME


def new_index() -> dict:
    return {"schemaVersion": SCHEMA_VERSION, "updated": today(), "epics": []}


def load(project: Project) -> dict:
    """The index, or an empty one when there is none yet."""
    path = index_path(project)
    if not path.exists():
        return new_index()
    rel = project.rel(path)
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        raise WsError(f"{rel}: not valid JSON: {e}") from None
    if not isinstance(data, dict) or not isinstance(data.get("epics"), list):
        raise WsError(f"{rel}: not an epics index (no `epics` list)")
    for n, epic in enumerate(data["epics"], 1):
        if not isinstance(epic, dict) or not isinstance(epic.get("id"), str):
            raise WsError(f"{rel}: epic row {n} has no id")
        features = epic.setdefault("features", [])
        if not isinstance(features, list) or not all(
                isinstance(f, dict) and isinstance(f.get("id"), str) for f in features):
            raise WsError(f"{rel}: {epic['id']}: every feature row needs an id")
    return data


def save(project: Project, data: dict) -> None:
    data["updated"] = today()
    path = index_path(project)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, data)


def parse_ref(ref: str) -> tuple[str, str | None]:
    """(epic, feature) from `epic` or `epic/feature`."""
    parts = ref.split("/")
    if len(parts) > 2 or not all(registry.ID_RE.match(p) for p in parts):
        raise WsError(f"{ref!r} is not an epic or epic/feature ref: {ID_RULE}")
    return parts[0], parts[1] if len(parts) == 2 else None


def _row(rows: list[dict], row_id: str) -> dict | None:
    return next((r for r in rows if r["id"] == row_id), None)


def find(data: dict, ref: str) -> tuple[dict, dict | None]:
    """(epic row, feature row or None) for a ref, or a WsError naming what doesn't exist."""
    epic_id, feature_id = parse_ref(ref)
    epic = _row(data["epics"], epic_id)
    if epic is None:
        raise WsError(f"no epic {epic_id!r} (see `ws epic list --all`)")
    if feature_id is None:
        return epic, None
    feature = _row(epic["features"], feature_id)
    if feature is None:
        raise WsError(f"epic {epic_id!r} has no feature {feature_id!r} "
                      f"(see `ws epic show {epic_id}`)")
    return epic, feature


def check_ref(data: dict, ref: str, *, feature: bool) -> None:
    """A WsError unless `ref` names an existing epic (feature=False) or feature (feature=True)."""
    epic_id, feature_id = parse_ref(ref)
    if feature and feature_id is None:
        raise WsError(f"{ref!r} is an epic, not a feature: a feature ref is <epic>/<feature>")
    if not feature and feature_id is not None:
        raise WsError(f"{ref!r} is a feature, not an epic")
    find(data, ref)


def epic_of(feature_ref: str) -> str:
    return feature_ref.split("/", 1)[0]


def spec_path(project: Project, epic_id: str, feature_id: str | None = None) -> Path:
    name = f"{feature_id}.md" if feature_id else EPIC_FILE
    return folder(project) / epic_id / name


def create(project: Project, ref: str, title: str, summary: str) -> tuple[dict, Path]:
    """Scaffold a spec from its template and add its row as proposed. Checks everything before
    writing anything, so a refusal leaves the tree as it was."""
    epic_id, feature_id = parse_ref(ref)
    data = load(project)
    epic = _row(data["epics"], epic_id)
    if feature_id is None:
        if epic is not None:
            raise WsError(f"epic {epic_id!r} already exists")
    else:
        if epic is None:
            raise WsError(f"no epic {epic_id!r}: create it first with `ws epic new {epic_id}`")
        if _row(epic["features"], feature_id) is not None:
            raise WsError(f"feature {ref!r} already exists")
        if f"{feature_id}.md".lower() == EPIC_FILE.lower():
            raise WsError(f"a feature can't be called {feature_id!r}: its spec would be the "
                          f"epic's {EPIC_FILE}")
    path = spec_path(project, epic_id, feature_id)
    if path.exists():
        raise WsError(f"{project.rel(path)} already exists")
    if not title.strip() or not summary.strip():
        raise WsError("a title and a summary are both needed")

    template = TEMPLATES_DIR / (FEATURE_TEMPLATE if feature_id else EPIC_FILE)
    values = {"ID": ref, "EPIC": epic_id, "TITLE": title, "SUMMARY": summary, "DATE": today()}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(registry.render(template.read_text(), values))
    row = {"id": feature_id or epic_id, "title": title, "summary": summary,
           "status": "proposed", "created": today()}
    if feature_id is None:
        data["epics"].append({**row, "features": []})
    else:
        epic["features"].append(row)
    save(project, data)
    return row, path


def set_status(project: Project, ref: str, status: str) -> dict:
    """Set a stored status by hand. `done` is close's to set on a feature, and only close moves
    one away from done (D009), so a close record never names a feature that isn't done. An
    epic with features follows them, so it takes `done` only while it has none, and not while
    a workstream linked to it is open."""
    if status not in STATUS_VALUES:
        raise WsError(f"status must be one of {', '.join(STATUS_VALUES)}")
    data = load(project)
    epic, feature = find(data, ref)
    # Only `done` reads the registry, so other statuses don't depend on it loading.
    rows = registry.load(project)["workstreams"] if status == "done" else []
    refusal = status_refusal(data, rows, ref, status)
    if refusal:
        raise Refused(refusal)
    row = feature or epic
    row["status"] = status
    save(project, data)
    return row


def status_refusal(data: dict, rows: list[dict], ref: str, status: str) -> str | None:
    """Why `set_status` would refuse to store `status` on `ref` now, or None if it would
    accept it. `data` is the epics index and `rows` the registry's workstream rows; `ref` must
    exist in `data`. The snapshot offers each status this accepts (T6 of epic_views)."""
    epic, feature = find(data, ref)
    if feature is not None and feature.get("status") == "done":
        return f"{ref} is done, and only ws close changes a done feature; it stays done"
    if status != "done":
        return None
    if feature is not None:
        return f"{ref}: {ONLY_CLOSE}, when a workstream that implements it closes"
    if epic["features"]:
        return (f"{ref}: an epic with features is done when they are; only an epic "
                "with none is marked done by hand")
    still_open = linked(_open_rows(rows), epic["id"])
    if still_open:
        return (f"{ref}: linked workstream(s) still open: {', '.join(still_open)}; "
                "close them first")
    return None


def status_choices(data: dict, rows: list[dict], ref: str) -> list[str]:
    """The stored statuses `set_status` would accept on `ref` now, other than its current one."""
    epic, feature = find(data, ref)
    current = (feature or epic).get("status")
    return [s for s in STATUS_VALUES
            if s != current and status_refusal(data, rows, ref, s) is None]


def _open_rows(rows: list[dict]) -> list[dict]:
    return [w for w in rows if w.get("status") in registry.OPEN_STATUSES]


def derived(index: dict, rows: list[dict]) -> dict[str, str]:
    """The shown status of every epic and feature, by ref (`epic`, `epic/feature`).

    A feature is `active` while a linked workstream is open, else its stored status. An epic
    is `dropped` if stored so; else `active` if a feature is active or a workstream linked to
    it is open; else `done` if it has features, all done or dropped and at least one done;
    else its stored status. Nothing stored changes."""
    open_rows = _open_rows(rows)
    shown: dict[str, str] = {}
    for epic in index["epics"]:
        feature_status = []
        for f in epic["features"]:
            status = "active" if linked(open_rows, epic["id"], f["id"]) else f.get("status")
            shown[f"{epic['id']}/{f['id']}"] = status
            feature_status.append(status)
        if epic.get("status") == "dropped":
            status = "dropped"
        elif "active" in feature_status or linked(open_rows, epic["id"]):
            status = "active"
        elif (feature_status and "done" in feature_status
              and all(s in ("done", "dropped") for s in feature_status)):
            status = "done"
        else:
            status = epic.get("status")
        shown[epic["id"]] = status
    return shown


def implemented_by(rows: list[dict], ref: str) -> list[dict]:
    """The closed workstream rows whose close record lists this feature as done."""
    return [w for w in rows
            if ref in (((w.get("closed") or {}).get("features") or {}).get("done") or [])]


def mark_done(project: Project, refs: list[str]) -> None:
    """Set these features' stored status to done. Only `registry.close` and `registry.close_record`
    (`ws close --record`, D026) call this."""
    if not refs:
        return
    data = load(project)
    for ref in refs:
        _, feature = find(data, ref)
        feature["status"] = "done"
    save(project, data)


def linked(rows: list[dict], epic_id: str, feature_id: str | None = None) -> list[str]:
    """The workstreams whose registry row links to this epic, or to this feature."""
    if feature_id is None:
        return [w["id"] for w in rows if epic_id in (w.get("epics") or [])]
    ref = f"{epic_id}/{feature_id}"
    return [w["id"] for w in rows if ref in (w.get("features") or [])]


def placeholders(text: str) -> list[str]:
    return sorted(set(registry.PLACEHOLDER_RE.findall(text)))


def spec_problems(text: str, rel: str, status: object, kind: str) -> list[str]:
    """What is wrong with one spec of kind `epic` or `feature`: a section its kind's shape lacks
    (unless it has every legacy section), a repeated item id, or a template placeholder left
    in a spec past proposed."""
    shape = EPIC_SECTIONS if kind == "epic" else FEATURE_SECTIONS
    missing = [name for name in shape if plan.find_section(text, name) is None]
    if missing and all(plan.find_section(text, name) is not None for name in LEGACY_SECTIONS):
        missing = []
    problems = [f"{rel}: no `## {name}` section" for name in missing]
    seen: list[str] = []
    for section in plan.sections(text):
        match = SPEC_ID_RE.match(section.title)
        if match:
            if match[1] in seen:
                problems.append(f"{rel}: {match[1]} is used by more than one heading")
            seen.append(match[1])
    if status in FILLED_STATUSES:
        problems += [f"{rel}: {status} but still has the {{{{{slot}}}}} placeholder"
                     for slot in placeholders(text)]
    return sorted(set(problems), key=problems.index)


def _row_problems(row: dict, where: str) -> list[str]:
    problems = [f"{where}: missing {key}" for key in ROW_KEYS
                if not isinstance(row.get(key), str) or not row.get(key)]
    if row.get("status") and row.get("status") not in STATUS_VALUES:
        problems.append(f"{where}: status {row.get('status')!r} not in {list(STATUS_VALUES)}")
    if isinstance(row.get("id"), str) and not registry.ID_RE.match(row["id"]):
        problems.append(f"{where}: id {row['id']!r} breaks the id rule")
    return problems


def validate(project: Project) -> list[str]:
    """The index against the spec files: every row has its spec, every spec a row, and each spec
    passes spec_problems. A project with neither an index nor the folder has nothing to check."""
    root = folder(project)
    if not root.exists():
        return []
    try:
        data = load(project)
    except WsError as e:
        return [str(e)]
    index_rel = f"{project.config.epics_dir}/{INDEX_NAME}"
    problems: list[str] = []
    if data.get("schemaVersion") != SCHEMA_VERSION:
        problems.append(f"{index_rel}: schemaVersion {data.get('schemaVersion')!r} is not "
                        f"{SCHEMA_VERSION}")
    expected: set[Path] = set()
    epic_ids = [e["id"] for e in data["epics"]]
    problems += [f"{index_rel}: duplicate epic id: {i}"
                 for i in sorted({i for i in epic_ids if epic_ids.count(i) > 1})]
    for epic in data["epics"]:
        problems += _row_problems(epic, f"{index_rel}: {epic['id']}")
        feature_ids = [f["id"] for f in epic["features"]]
        problems += [f"{index_rel}: {epic['id']}: duplicate feature id: {i}"
                     for i in sorted({i for i in feature_ids if feature_ids.count(i) > 1})]
        rows = [(None, epic)] + [(f["id"], f) for f in epic["features"]]
        for feature_id, row in rows:
            ref = f"{epic['id']}/{feature_id}" if feature_id else epic["id"]
            if feature_id:
                problems += _row_problems(row, f"{index_rel}: {ref}")
            if not all(registry.ID_RE.match(p) for p in ref.split("/")):
                continue
            path = spec_path(project, epic["id"], feature_id)
            expected.add(path.resolve())
            rel = f"{project.config.epics_dir}/{epic['id']}/{path.name}"
            if not path.is_file():
                problems.append(f"{rel}: missing (the spec of {ref} in {INDEX_NAME})")
                continue
            problems += spec_problems(path.read_text(), rel, row.get("status"),
                                      "feature" if feature_id else "epic")
    for path in sorted(root.glob("*/*.md")):
        if path.resolve() not in expected:
            problems.append(f"{project.config.epics_dir}/{path.parent.name}/{path.name}: "
                            f"a spec with no row in {INDEX_NAME} (`ws epic new` adds both)")
    return problems
